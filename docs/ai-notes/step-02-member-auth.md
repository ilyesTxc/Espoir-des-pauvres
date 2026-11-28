# Step 2: Member and AuthService

**Asked:** `Member` extends Django's user; `log_in`, `log_out`, `change_password`, `deactivate`;
hashed passwords; session timeout setting; `AuthService` (login, logout, account management);
Gherkin "Log in" (success, wrong password, expired session); deactivated member cannot log in.

**Decision:** `Member(AbstractUser)`. `first_name`/`last_name` removed; `full_name` and `phone`
added; `password_hash` is a property over Django's `password` field (same hashed value).
`AUTH_USER_MODEL = "app.Member"`; contenttypes, auth and sessions apps added.
The initial migration was regenerated (changing the user model after a first migration is not supported).

**Reading of the reference (to check):**
- `Member.log_in(password)` checks the password and records `last_login`; it returns a bool.
  Opening the session needs the request, so `AuthService.login(request, ...)` does it.
- `Member.log_out()` closes every open session of the member; `AuthService.logout(request)`
  closes the current one.
- `deactivate()` also closes the member's sessions.
- All login failures raise the same `InvalidCredentials` (no hint whether the username exists).

**AuthService method names are ours** (the reference gives none): `login`, `logout`,
`current_member`, `create_member`, `change_password`, `deactivate_member`.

**Answers from the team (applied):**
1. Session timeout: 1 hour of inactivity.
2. Password rules: Django's four standard validators (similarity to user data, minimum length 8,
   common password, all digits).
3. Roles: any visitor may create an account (never an administrator); only an administrator
   (`is_staff` and active) may deactivate or reactivate accounts (`PermissionDenied` otherwise).
4. A deactivated account can be reactivated (`Member.reactivate`, `AuthService.reactivate_member`).
5. Administrators exist only through `python manage.py createsuperuser`. No member can be turned
   into one: `Member.save()` refuses to set `is_staff` or `is_superuser` on an existing member, and
   `create_member` has no such parameter. (A raw `QuerySet.update()` or SQL would bypass the model.)
6. Lockout: 5 failed logins in a row from one IP address block that address for 15 minutes, for
   every account. New model `LoginThrottle` (one row per address; NOT in the class reference, so
   the model count is 23). Unknown usernames and deactivated accounts count as failures. The block
   is not extended by attempts during it, a success resets the count, and the account itself is
   never locked. Only `REMOTE_ADDR` is trusted (`X-Forwarded-For` can be forged).

**Open questions:**
1. Behind a reverse proxy `REMOTE_ADDR` is the proxy's address: all users would share one counter.
   How will the app be deployed? A trusted-proxy setting is needed then.
2. Many users behind one shared address (an office, a mobile network) block each other. Accepted?
3. Can an administrator deactivate their own account or the last administrator? Currently yes.
4. `LoginThrottle` rows are never deleted. Add a clean-up of old rows (Step 9, with backups)?
5. `Member` still inherits `email`, `groups`, `date_joined` from Django. Keep or hide?

**Result:** ruff and bandit clean, 98 tests green (MySQL and SQLite), member.py coverage 93 percent
(uncovered: `__str__`, `get_full_name`, `get_short_name`, one branch).
