# SPDX-License-Identifier: MIT
"""Upstream's privileged helpers (/usr/libexec/galaxy-companion-*), run
through pkexec as the GTK window runs them."""
from PySide6.QtCore import QProcess

# pkexec's own exit codes: the prompt was dismissed, or polkit said no.
PKEXEC_REFUSED = (126, 127)


class Refused(str):
    """The reason of a run that pkexec did not allow, for the pages where
    upstream says nothing after a dismissed password prompt."""


def failure(exit_code, crashed, output):
    """Why a helper run failed, in words for the user; None when it worked."""
    if crashed:
        return output or "something went wrong"
    if exit_code == 0:
        return None
    if exit_code in PKEXEC_REFUSED:
        return Refused(output or "not authorized")
    return output or f"something went wrong (code {exit_code})"


def run_privileged(parent, argv, done, typed=None):
    """Starts `pkexec argv`; calls done(None) or done(reason) when it ends.
    `typed` is a text for the helper's standard input, never a secret."""
    process = QProcess(parent)
    process.setProgram("pkexec")
    process.setArguments(argv)
    if typed is None:
        process.setStandardInputFile(QProcess.nullDevice())

    def finished(exit_code, exit_status):
        output = bytes(process.readAllStandardError()).decode(errors="replace").strip()
        process.deleteLater()
        done(failure(exit_code, exit_status == QProcess.ExitStatus.CrashExit, output))

    def error_occurred(error):
        # Only a failed start ends without `finished`.
        if error == QProcess.ProcessError.FailedToStart:
            process.deleteLater()
            done(process.errorString())

    process.finished.connect(finished)
    process.errorOccurred.connect(error_occurred)
    process.start()
    if typed is not None:
        process.write(typed.encode())
        process.closeWriteChannel()
