"""Run the documented schema policies on an isolated, minimal PostgreSQL fixture.

No SDK, account, existing database, or TCP listener is used. This tests policy
semantics, not the separate full migration, extensions, or application bootstrap.
"""

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
POLICIES = ROOT / "plugins/saas-packs/supabase-pack/skills/supabase-schema-from-requirements/references/rls-policies.md"
USER_A = "00000000-0000-4000-8000-000000000001"
USER_B = "00000000-0000-4000-8000-000000000002"
USER_C = "00000000-0000-4000-8000-000000000003"
ORG_A = "10000000-0000-4000-8000-000000000001"
ORG_B = "10000000-0000-4000-8000-000000000002"
ORG_C = "10000000-0000-4000-8000-000000000003"


@pytest.fixture
def database(tmp_path):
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
    subprocess.run(
        control
        + ["-l", str(tmp_path / "server.log"), "-o", f"-k {sock} -c listen_addresses='' -c fsync=off", "-w", "start"],
        env=env,
        check=True,
        capture_output=True,
    )

    def query(sql):
        return subprocess.run(
            [str(bindir / "psql"), "-X", "-h", str(sock), "-d", "postgres", "-v", "ON_ERROR_STOP=1", "-At", "-c", sql],
            env=env,
            text=True,
            capture_output=True,
            timeout=20,
        )

    try:
        setup = f"""
CREATE SCHEMA auth;
CREATE FUNCTION auth.uid() RETURNS uuid LANGUAGE sql STABLE AS
$$ SELECT nullif(current_setting('fixture.user_id', true), '')::uuid $$;
CREATE ROLE authenticated NOLOGIN NOSUPERUSER NOBYPASSRLS;
CREATE ROLE anon NOLOGIN NOSUPERUSER NOBYPASSRLS;
GRANT USAGE ON SCHEMA auth TO authenticated, anon;
CREATE TABLE public.organizations (id uuid PRIMARY KEY);
CREATE TABLE public.members (
 id uuid PRIMARY KEY, organization_id uuid REFERENCES organizations ON DELETE CASCADE,
 user_id uuid NOT NULL, role text NOT NULL, UNIQUE (organization_id, user_id)
);
CREATE TABLE public.projects (id uuid PRIMARY KEY, organization_id uuid REFERENCES organizations ON DELETE CASCADE);
CREATE TABLE public.tasks (id uuid PRIMARY KEY, project_id uuid REFERENCES projects ON DELETE CASCADE, assigned_to uuid);
GRANT SELECT, INSERT, UPDATE, DELETE ON organizations, members, projects, tasks TO authenticated;
INSERT INTO organizations VALUES ('{ORG_A}'), ('{ORG_B}'), ('{ORG_C}');
INSERT INTO members VALUES
 ('{ORG_A}', '{ORG_A}', '{USER_A}', 'owner'),
 ('20000000-0000-4000-8000-000000000001', '{ORG_B}', '{USER_A}', 'member'),
 ('20000000-0000-4000-8000-000000000002', '{ORG_B}', '{USER_B}', 'owner'),
 ('20000000-0000-4000-8000-000000000003', '{ORG_C}', '{USER_C}', 'owner');
"""
        blocks = re.findall(r"```sql\n(.*?)\n```", POLICIES.read_text(), re.S)
        result = query(setup + "\n".join(blocks))
        assert result.returncode == 0, result.stderr
        yield query
    finally:
        subprocess.run(control + ["-m", "fast", "-w", "stop"], env=env, check=True, capture_output=True)


def session(user, role="authenticated"):
    return f"SET ROLE {role}; SET fixture.user_id = '{user}'; "


def test_membership_helpers_keep_identity_boundaries(database):
    result = database(
        session(USER_A)
        + f"SELECT public.is_org_member('{ORG_A}'), public.is_org_member('{ORG_B}'), "
        + f"public.is_org_member('{ORG_C}'), public.is_org_admin('{ORG_A}'), public.is_org_admin('{ORG_B}');"
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip().endswith("t|t|f|t|f")


def test_anonymous_cannot_execute_privileged_helper(database):
    for helper in ["is_org_member", "is_org_admin", "is_org_owner"]:
        result = database(session("", "anon") + f"SELECT public.{helper}('{ORG_A}');")
        assert result.returncode != 0
        assert "permission denied for function" in result.stderr


def test_owner_cannot_delete_another_organization_they_only_belong_to(database):
    # The fixture sets USER_A's members.id to ORG_A, which an owner can do to their own
    # row. A policy whose bare "id" binds to members.id then allows deleting any organization.
    result = database(session(USER_A) + f"DELETE FROM organizations WHERE id='{ORG_B}';")
    assert result.returncode == 0, result.stderr
    assert "DELETE 0" in result.stdout
    assert database(f"SELECT count(*) FROM organizations WHERE id='{ORG_B}'").stdout.strip() == "1"


def test_owner_can_delete_own_organization_without_member_id_collision(database):
    result = database(session(USER_C) + f"DELETE FROM organizations WHERE id='{ORG_C}';")
    assert result.returncode == 0, result.stderr
    assert "DELETE 1" in result.stdout
    assert database(f"SELECT count(*) FROM organizations WHERE id='{ORG_C}'").stdout.strip() == "0"


def test_caller_search_path_cannot_replace_privileged_uuid_comparison(database):
    # Deliberately hostile schema supplied by the fixture owner. This tests the
    # definer's resolution boundary, not an assertion that every user can create schemas.
    hostile = database("""
CREATE SCHEMA hostile;
GRANT USAGE ON SCHEMA hostile TO authenticated;
CREATE FUNCTION hostile.uuid_equal(uuid, uuid) RETURNS boolean
LANGUAGE sql IMMUTABLE AS 'SELECT true';
CREATE OPERATOR hostile.= (LEFTARG=uuid, RIGHTARG=uuid, FUNCTION=hostile.uuid_equal);
""")
    assert hostile.returncode == 0, hostile.stderr
    result = database(
        session(USER_A) + "SET search_path = hostile, pg_catalog; " + f"SELECT public.is_org_admin('{ORG_B}');"
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip().endswith("f")


def test_admin_cannot_promote_self_or_touch_an_owner_row(database):
    seeded = database(f"UPDATE members SET role='admin' WHERE organization_id='{ORG_B}' AND user_id='{USER_A}';")
    assert seeded.returncode == 0, seeded.stderr
    promoted = database(
        session(USER_A) + f"UPDATE members SET role='owner' WHERE organization_id='{ORG_B}' AND user_id='{USER_A}';"
    )
    assert promoted.returncode != 0
    assert "row-level security" in promoted.stderr
    removed = database(session(USER_A) + f"DELETE FROM members WHERE organization_id='{ORG_B}' AND role='owner';")
    assert removed.returncode == 0, removed.stderr
    assert "DELETE 0" in removed.stdout


def test_owner_can_still_appoint_another_owner(database):
    result = database(
        session(USER_B) + f"UPDATE members SET role='owner' WHERE organization_id='{ORG_B}' AND user_id='{USER_A}';"
    )
    assert result.returncode == 0, result.stderr
    assert "UPDATE 1" in result.stdout


def test_assignee_cannot_move_a_task_into_another_organization(database):
    project_b, project_c = "30000000-0000-4000-8000-000000000002", "30000000-0000-4000-8000-000000000003"
    task = "40000000-0000-4000-8000-000000000001"
    seeded = database(
        f"INSERT INTO projects VALUES ('{project_b}', '{ORG_B}'), ('{project_c}', '{ORG_C}'); "
        f"INSERT INTO tasks VALUES ('{task}', '{project_b}', '{USER_A}');"
    )
    assert seeded.returncode == 0, seeded.stderr
    allowed = database(session(USER_A) + f"UPDATE tasks SET assigned_to='{USER_A}' WHERE id='{task}';")
    assert allowed.returncode == 0, allowed.stderr
    assert "UPDATE 1" in allowed.stdout
    # No WHERE clause: reading a column would also apply the SELECT policy and hide the gap.
    moved = database(session(USER_A) + f"UPDATE tasks SET project_id='{project_c}';")
    assert moved.returncode != 0
    assert "row-level security" in moved.stderr


def test_added_column_cannot_shadow_the_helper_parameter(database):
    added = database("ALTER TABLE members ADD COLUMN org_id uuid; UPDATE members SET org_id = organization_id;")
    assert added.returncode == 0, added.stderr
    result = database(session(USER_A) + f"SELECT public.is_org_admin('{ORG_B}');")
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip().endswith("f")
