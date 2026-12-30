"""Run the SQL published in supabase-security-basics on an isolated PostgreSQL.

auth.uid() is a stub. No SDK, account, existing database, or TCP listener is used.
"""

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "plugins/saas-packs/supabase-pack/skills/supabase-security-basics"
USER_A = "00000000-0000-4000-8000-000000000001"
USER_B = "00000000-0000-4000-8000-000000000002"


def published(marker, name="SKILL.md"):
    """Return the one SQL block in the skill file that contains marker."""
    blocks = [b for b in re.findall(r"```sql\n(.*?)\n```", (SKILL / name).read_text(), re.S) if marker in b]
    assert len(blocks) == 1, f"expected one SQL block with {marker!r}, found {len(blocks)}"
    return blocks[0]


@pytest.fixture
def query(tmp_path):
    candidates = sorted(Path("/usr/lib/postgresql").glob("*/bin/initdb"))
    initdb = shutil.which("initdb") or (str(candidates[-1]) if candidates else None)
    if not initdb or os.geteuid() == 0:
        pytest.skip("Requires PostgreSQL binaries and a non-root test user")
    bindir = Path(initdb).parent
    data, sock = tmp_path / "data", tmp_path / "socket"
    sock.mkdir(mode=0o700)
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
    env["LC_ALL"] = "C"
    subprocess.run(
        [initdb, "-D", str(data), "-A", "trust", "--no-locale", "--no-sync"], env=env, check=True, capture_output=True
    )
    control = [str(bindir / "pg_ctl"), "-D", str(data)]
    options = f"-k {sock} -c listen_addresses='' -c fsync=off"
    subprocess.run(
        control + ["-l", str(tmp_path / "server.log"), "-o", options, "-w", "start"],
        env=env,
        check=True,
        capture_output=True,
    )

    def run(sql):
        command = [str(bindir / "psql"), "-X", "-q", "-h", str(sock), "-d", "postgres"]
        command += ["-v", "ON_ERROR_STOP=1", "-At", "-c", sql]
        return subprocess.run(command, env=env, text=True, capture_output=True, timeout=20)

    try:
        setup = run(f"""
CREATE SCHEMA auth;
CREATE FUNCTION auth.uid() RETURNS uuid LANGUAGE sql STABLE AS
$$ SELECT nullif(current_setting('fixture.user_id', true), '')::uuid $$;
CREATE ROLE authenticated NOLOGIN;
CREATE ROLE anon NOLOGIN;
GRANT USAGE ON SCHEMA auth, public TO authenticated, anon;
CREATE TABLE public.posts (id int, author_id uuid);
ALTER TABLE public.posts ENABLE ROW LEVEL SECURITY;
GRANT SELECT, INSERT ON public.posts TO authenticated;
CREATE TABLE public.notes (id int, user_id uuid);
INSERT INTO public.notes VALUES (1, '{USER_B}');
ALTER TABLE public.notes ENABLE ROW LEVEL SECURITY;
CREATE POLICY own ON public.notes FOR SELECT USING (auth.uid() = user_id);
""")
        assert setup.returncode == 0, setup.stderr
        yield run
    finally:
        subprocess.run(control + ["-m", "immediate", "stop"], env=env, check=True, capture_output=True)


def as_user(user, sql):
    return f"SET fixture.user_id = '{user}'; SET ROLE authenticated; {sql}"


def test_insert_policy_refuses_another_users_author_id(query):
    applied = query(published("ON public.posts FOR INSERT"))
    assert applied.returncode == 0, applied.stderr
    forged = query(as_user(USER_A, f"INSERT INTO posts VALUES (1, '{USER_B}')"))
    assert "violates row-level security policy" in forged.stderr
    own = query(as_user(USER_A, f"INSERT INTO posts VALUES (2, '{USER_A}')"))
    assert own.returncode == 0, own.stderr


def test_audit_finds_the_view_and_function_that_skip_rls(query):
    created = query("""
CREATE VIEW public.leaky AS SELECT * FROM public.notes;
CREATE VIEW public.safe WITH (security_invoker = true) AS SELECT * FROM public.notes;
CREATE FUNCTION public.open_fn() RETURNS SETOF public.notes LANGUAGE sql SECURITY DEFINER
SET search_path = '' AS $$ SELECT * FROM public.notes $$;
CREATE FUNCTION public.closed_fn() RETURNS int LANGUAGE sql SECURITY DEFINER SET search_path = '' AS $$ SELECT 1 $$;
REVOKE EXECUTE ON FUNCTION public.closed_fn() FROM PUBLIC;
GRANT SELECT ON public.notes, public.leaky, public.safe TO authenticated;
""")
    assert created.returncode == 0, created.stderr
    for source, rows in (("notes", "0"), ("leaky", "1"), ("safe", "0"), ("open_fn()", "1")):
        assert query(as_user(USER_A, f"SELECT count(*) FROM {source}")).stdout.strip() == rows, source
    audit = query(published("Audit: public views", "references/rls-bypass-audit.md"))
    assert audit.stdout.split() == ["public|leaky", "open_fn()"], audit.stderr


def test_missing_grant_and_missing_policy_look_different(query):
    query("DROP POLICY own ON public.notes; CREATE POLICY all_rows ON public.notes FOR SELECT USING (true)")
    assert "permission denied for table notes" in query(as_user(USER_A, "SELECT * FROM notes")).stderr
    query("DROP POLICY all_rows ON public.notes; GRANT SELECT ON public.notes TO authenticated")
    no_policy = query(as_user(USER_A, "SELECT * FROM notes"))
    assert (no_policy.returncode, no_policy.stdout) == (0, "")
