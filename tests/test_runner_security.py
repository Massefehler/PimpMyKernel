import io
import json
import os
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from support import GermanTestCase
from pathlib import Path
from unittest.mock import patch

from pimpmykernel.build import cleanup_workspace, create_workspace, extract_sources
from pimpmykernel.kernel_packages import DEBUG_SYMBOLS_FAILED
from pimpmykernel.models import Cancelled, KernelError
from pimpmykernel.privileged import install, read_config, validate_packages
from pimpmykernel.runner import BUILD_LOCALE, CommandRunner

GERMAN_DESKTOP = {"LANG": "de_DE.UTF-8", "LANGUAGE": "de_DE:de", "LC_ALL": "de_DE.UTF-8",
                  "LC_MESSAGES": "de_DE.UTF-8", "LC_TIME": "de_DE.UTF-8"}
# Like the kernel's top-level Makefile, which drops LC_ALL for all recipes.
KERNEL_LIKE_MAKEFILE = "unexport LC_ALL\nall:\n\t@sh ./probe.sh\n"
# The Build ID parse of scripts/package/builddeb for the -dbg package.
BUILDDEB_PROBE = r"""printf 'LANG=%s LANGUAGE=%s LC_ALL=%s LC_MESSAGES=%s\n' \
    "$LANG" "${LANGUAGE-unset}" "${LC_ALL-unset}" "${LC_MESSAGES-unset}"
if [ -n "$PMK_ELF" ]; then
    buildid=$(readelf -n "$PMK_ELF" | sed -n 's@^.*Build ID: \(..\)\(.*\)@\1/\2@p')
    printf 'link=.build-id/%s.debug\n' "$buildid"
fi
"""


def build_deb(directory: Path, name: str) -> Path:
    staging = directory / name
    (staging / "DEBIAN").mkdir(parents=True)
    (staging / "DEBIAN/control").write_text(f"Package: {name}\nVersion: 7.2.9-1\nArchitecture: amd64\n"
                                            "Maintainer: Test <test@example.invalid>\n"
                                            "Description: Local kernel workflow fixture\n")
    target = directory / f"{name}_7.2.9-1_amd64.deb"
    subprocess.run(["dpkg-deb", "--build", str(staging), str(target)], check=True, capture_output=True)
    return target


class RunnerTests(GermanTestCase):
    def test_build_environment_is_untranslated_and_ignores_desktop_locale(self):
        with patch.dict(os.environ, GERMAN_DESKTOP):
            env = CommandRunner(threading.Event(), lambda _: None).environment()
        self.assertEqual((env["LANG"], env["LC_ALL"]), (BUILD_LOCALE, BUILD_LOCALE))
        self.assertNotIn("LANGUAGE", env)
        self.assertEqual([name for name in env if name.startswith("LC_")], ["LC_ALL"])

    @unittest.skipUnless(shutil.which("make"), "make required")
    def test_locale_reaches_recipes_of_a_makefile_that_unexports_lc_all(self):
        elf = os.path.realpath(sys.executable)
        if not (shutil.which("readelf") and "Build ID:" in subprocess.run(
                ["readelf", "-n", elf], capture_output=True, text=True, env={**os.environ, "LC_ALL": "C"}).stdout):
            elf = ""  # Without a build ID only the environment can be checked.
        with tempfile.TemporaryDirectory() as tmp:
            tree = Path(tmp)
            (tree / "Makefile").write_text(KERNEL_LIKE_MAKEFILE)
            (tree / "probe.sh").write_text(BUILDDEB_PROBE)
            with patch.dict(os.environ, {**GERMAN_DESKTOP, "PMK_ELF": elf}):
                _, output = CommandRunner(threading.Event(), lambda _: None).run(["make", "-s"], tree)
        self.assertIn(f"LANG={BUILD_LOCALE} LANGUAGE=unset LC_ALL=unset LC_MESSAGES=unset", output)
        if elf:
            # A translated "Build-ID:" would yield the shared link .build-id/.debug.
            self.assertRegex(output, r"link=\.build-id/[0-9a-f]{2}/[0-9a-f]+\.debug")

    def test_accepted_exit_codes_are_returned_instead_of_raised(self):
        runner = CommandRunner(threading.Event(), lambda _: None)
        code, _ = runner.run([sys.executable, "-c", "raise SystemExit(3)"], accept=(3,))
        self.assertEqual(code, 3)
        with self.assertRaisesRegex(KernelError, "Fehler 4"):
            runner.run([sys.executable, "-c", "raise SystemExit(4)"], accept=(3,))

    def test_child_temporary_files_use_the_private_job_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp) / "job-tmp"
            directory.mkdir()
            runner = CommandRunner(threading.Event(), lambda _: None, temp_dir=directory)
            script = ("import json,os,tempfile; input(); "
                      "f=tempfile.NamedTemporaryFile(delete=False); f.close(); "
                      "print(json.dumps({'file':f.name,'env':[os.environ[k] for k in ('TMPDIR','TMP','TEMP')]}))")
            _, captured = runner.run([sys.executable, "-c", script], defaults=True)
            details = json.loads(captured)
            self.assertEqual(Path(details["file"]).parent, directory)
            self.assertEqual(details["env"], [str(directory)] * 3)
            self.assertEqual(list(directory.iterdir()), [Path(details["file"])])

    def test_live_output_and_oldconfig_default_answers(self):
        logs = []
        runner = CommandRunner(threading.Event(), logs.append)
        code, captured = runner.run([sys.executable, "-c", "import sys; print('first'); print(repr(input())); print('last')"], defaults=True)
        self.assertEqual(code, 0)
        self.assertIn("''", captured)
        self.assertIn("first", logs)
        self.assertIn("last", logs)

    def test_failure_is_reported_with_output(self):
        runner = CommandRunner(threading.Event(), lambda _: None)
        with self.assertRaisesRegex(KernelError, "meaningful-failure"):
            runner.run([sys.executable, "-c", "import sys; print('meaningful-failure'); sys.exit(7)"])

    def test_large_config_capture_is_complete_and_not_logged(self):
        logs = []
        runner = CommandRunner(threading.Event(), logs.append)
        _, output = runner.run([sys.executable, "-c", "for i in range(12000): print('CONFIG_ITEM_%s=y' % i)"],
                               capture_lines=None, log_output=False, echo=False)
        self.assertEqual(len(output.splitlines()), 12000)
        self.assertEqual(logs, [])

    def test_timeout_terminates_process(self):
        runner = CommandRunner(threading.Event(), lambda _: None)
        start = time.monotonic()
        with self.assertRaisesRegex(KernelError, "Zeitüberschreitung"):
            runner.run([sys.executable, "-c", "import time; time.sleep(30)"], timeout=0.2)
        self.assertLess(time.monotonic() - start, 4)

    def test_cancel_kills_even_a_sigterm_ignoring_child(self):
        with tempfile.TemporaryDirectory() as tmp:
            pid_file = Path(tmp) / "child.pid"
            event = threading.Event()
            child = "import signal,time; signal.signal(signal.SIGTERM,signal.SIG_IGN); time.sleep(30)"
            script = ("import subprocess,sys,time,pathlib; "
                      f"p=subprocess.Popen([sys.executable,'-c',{child!r}]); "
                      f"pathlib.Path({str(pid_file)!r}).write_text(str(p.pid)); time.sleep(30)")
            errors = []

            def run():
                try:
                    CommandRunner(event, lambda _: None).run([sys.executable, "-c", script])
                except Exception as exc:
                    errors.append(exc)

            worker = threading.Thread(target=run)
            worker.start()
            deadline = time.monotonic() + 5
            while not pid_file.exists() and time.monotonic() < deadline:
                time.sleep(0.01)
            self.assertTrue(pid_file.exists())
            pid = int(pid_file.read_text())
            time.sleep(0.15)
            event.set()
            worker.join(6)
            self.assertFalse(worker.is_alive())
            self.assertIsInstance(errors[0], Cancelled)
            # A killed child can briefly remain a zombie until the OS reaps it.
            status = Path(f"/proc/{pid}/status")
            try:
                details = status.read_text()
            except (FileNotFoundError, ProcessLookupError):
                pass  # Reaping can also happen between opening and reading /proc.
            else:
                self.assertIn("Z (zombie)", details)


class FilesystemSafetyTests(GermanTestCase):
    def test_cleanup_is_limited_to_marked_private_job(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "jobs"
            job = create_workspace(root)
            (job / "file").write_text("temporary")
            outside = Path(tmp) / "keep"
            outside.mkdir()
            (outside / "file").write_text("important")
            with self.assertRaises(KernelError):
                cleanup_workspace(outside, root)
            with self.assertRaises(KernelError):
                cleanup_workspace(root, root)
            cleanup_workspace(job, root)
            self.assertFalse(job.exists())
            self.assertEqual((outside / "file").read_text(), "important")

    def test_cleanup_rejects_symlink_even_with_valid_marker(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "jobs"
            job = create_workspace(root)
            link = root / "pmk-link"
            link.symlink_to(job)
            with self.assertRaises(KernelError):
                cleanup_workspace(link, root)
            self.assertTrue(job.exists())

    def test_archive_rejects_traversal_and_external_links(self):
        cases = [("linux-7.2.9/../../escape", None), ("linux-7.2.9/link", "/etc/passwd"),
                 ("other-root/Makefile", None)]
        for name, link in cases:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                archive = root / "source.tar"
                with tarfile.open(archive, "w") as tar:
                    member = tarfile.TarInfo(name)
                    if link:
                        member.type = tarfile.SYMTYPE
                        member.linkname = link
                        tar.addfile(member)
                    else:
                        member.size = 3
                        tar.addfile(member, io.BytesIO(b"bad"))
                workspace = root / "job"
                workspace.mkdir()
                with self.assertRaises(KernelError):
                    extract_sources(archive, workspace, "7.2.9", threading.Event(), lambda _: None)
                self.assertFalse((root / "escape").exists())

    def test_privileged_helper_rejects_arbitrary_config_and_packages(self):
        with self.assertRaises(ValueError):
            read_config("/etc/shadow")
        with self.assertRaises(ValueError):
            read_config("/boot/../etc/shadow")
        with self.assertRaises(ValueError):
            validate_packages(["--help"])
        with self.assertRaises(ValueError):
            validate_packages([])


@unittest.skipUnless(shutil.which("dpkg-deb"), "dpkg-deb required")
class PrivilegedInstallTests(GermanTestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="pmk-install-test-")
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        self.image = str(build_deb(root, "linux-image-7.2.9-pmk"))
        self.debug = str(build_deb(root, "linux-image-7.2.9-pmk-dbg"))
        self.headers = str(build_deb(root, "linux-headers-7.2.9-pmk"))

    def install(self, packages, results):
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch("pimpmykernel.privileged.subprocess.call", side_effect=results) as call, \
                redirect_stdout(stdout), redirect_stderr(stderr):
            code = install(packages)
        return code, [args.args[0] for args in call.call_args_list], stdout.getvalue() + stderr.getvalue()

    def test_debug_symbols_are_separated_from_the_kernel_packages(self):
        self.assertEqual(validate_packages([self.debug, self.image, self.headers]),
                         ([self.image, self.headers], [self.debug]))
        with self.assertRaisesRegex(ValueError, "kein Kernel-Image"):
            validate_packages([self.debug, self.headers])

    def test_kernel_is_set_up_before_the_debug_symbols(self):
        code, calls, _ = self.install([self.debug, self.image, self.headers], [0, 0])
        self.assertEqual(code, 0)
        self.assertEqual(calls, [["/usr/bin/apt-get", "install", "--yes", "--", self.image, self.headers],
                                 ["/usr/bin/apt-get", "install", "--yes", "--", self.debug]])

    def test_failed_debug_symbols_keep_the_installed_kernel(self):
        code, calls, output = self.install([self.image, self.debug, self.headers], [0, 100])
        self.assertEqual(code, DEBUG_SYMBOLS_FAILED)
        self.assertEqual(len(calls), 2)
        self.assertIn("Debugsymbole konnten nicht installiert werden", output)

    def test_failed_kernel_installation_skips_the_debug_symbols(self):
        code, calls, _ = self.install([self.image, self.debug], [100])
        self.assertEqual(code, 100)
        self.assertEqual(calls, [["/usr/bin/apt-get", "install", "--yes", "--", self.image]])

    def test_without_debug_symbols_apt_runs_once(self):
        code, calls, output = self.install([self.image, self.headers], [0])
        self.assertEqual((code, len(calls), output), (0, 1, ""))


if __name__ == "__main__":
    unittest.main()
