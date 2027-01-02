"""Forgot your MIRADE password? Run this in the terminal on the computer that runs MIRADE.
It sets a new password for the one account and signs it out everywhere. Your monitors and research data are not touched.
Usage: py -3.11 scripts/reset_password.py [--accounts accounts.db]"""
import argparse, getpass, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from mirade.auth import Accounts, AuthError

ap = argparse.ArgumentParser()
ap.add_argument("--accounts", default="accounts.db")
a = ap.parse_args()
if not os.path.exists(a.accounts):
    sys.exit(f"No accounts file at {a.accounts}. Start the site once and create your account first.")
acc = Accounts(a.accounts)
if not acc.count():
    sys.exit("There is no account yet. Open the site and create one.")
pw = getpass.getpass("New password (10 to 128 characters): ")
if pw != getpass.getpass("Type it again: "):
    sys.exit("The two passwords are different. Nothing was changed.")
try:
    name = acc.reset_password(pw)
except AuthError as e:
    sys.exit(f"{e} Nothing was changed.")
print(f"Done. The password for '{name}' is changed. Your monitors were not touched. Sign in with the new password.")
