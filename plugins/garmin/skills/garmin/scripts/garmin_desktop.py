"""Private desktop entry and native credential stores. No plaintext fallback."""

import subprocess
import sys

from garmin_reports import GarminError

SERVICE = "Subpowers Garmin"
ACCOUNT = "personal"
MISSING = "Secure storage is unavailable. Ask the Garmin skill to set up Mac Keychain access."


def store_errors():
    from keyring.errors import KeyringError

    return (KeyringError, OSError, RuntimeError, ValueError)


def backend():
    if sys.platform != "darwin":
        raise GarminError("Saving a connection requires a local Mac session.")
    try:
        from keyring.backends.macOS import Keyring

        return Keyring()
    except (ImportError, OSError, RuntimeError):
        raise GarminError(MISSING) from None


def load(store):
    try:
        return store.get_password(SERVICE, ACCOUNT)
    except store_errors():
        # Platform errors can contain private credential details.
        raise GarminError(MISSING) from None


def prompt():
    message = (
        "Enter your Garmin Personal API key here. This checks it with Garmin and saves it in this "
        "Mac’s Keychain for future chats. Cancel to leave it unchanged."
    )
    script = (
        'text returned of (display dialog "'
        + message
        + '" default answer "" with hidden answer with title "Connect Garmin" '
        'buttons {"Cancel", "Connect"} default button "Connect" cancel button "Cancel")'
    )
    try:
        result = subprocess.run(
            ["/usr/bin/osascript", "-e", script],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=300,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        raise GarminError("The private connection window could not open or timed out.") from None
    if result.returncode:
        if b"(-128)" in result.stderr:
            return None
        raise GarminError("Allow the Garmin connection window on your Mac and try again.")
    return result.stdout.decode("utf-8").rstrip("\r\n")


def connect(validate, replace=False):
    store = backend()
    if load(store) is not None and not replace:
        raise GarminError("A Garmin key is already saved. Check the connection or choose Reconnect to replace it.")
    key = prompt()
    if key is None:
        raise GarminError("Cancelled. Your saved connection was not changed.")
    validate(key)
    try:
        store.set_password(SERVICE, ACCOUNT, key)
    except store_errors():
        raise GarminError(
            "Garmin accepted your key, but your computer could not save it. Unlock secure storage."
        ) from None
    if load(store) != key:
        raise GarminError("Could not verify the saved key. Check your Mac’s Keychain.")
    print("Garmin accepted your key. Saved on this computer for future chats. Run a connection check to verify access.")


def disconnect():
    store = backend()
    if load(store) is None:
        raise GarminError("No saved Garmin key found on this computer.")
    try:
        store.delete_password(SERVICE, ACCOUNT)
    except store_errors():
        raise GarminError("Could not remove the saved key. Unlock your system credential store.") from None
    if load(store) is not None:
        raise GarminError("The saved key is still present. Remove Subpowers Garmin from your credential store.")
    print("Removed the saved key from this computer. Revoke the key in Garmin Connect to disable all copies.")
