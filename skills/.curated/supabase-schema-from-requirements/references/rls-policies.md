# Row Level Security policies — full worked example

This is the complete RLS policy set for the project-management schema (organizations,
members, projects, tasks). Every table exposed to the client has RLS enabled, and
authorization logic is factored into reusable `security definer` helper functions so it
is written once and referenced from many policies.

## Helper functions

Write helper functions first to avoid repeating authorization logic across policies.
A `security definer` function runs with its owner's rights and bypasses RLS, so each one
follows three rules:

1. **Pin the name lookup.** `set search_path = ''` plus schema-qualified tables stops a
   caller from substituting their own operator or table through their session's `search_path`.
2. **Qualify every name in the comparison.** Write `m.organization_id = is_org_admin.org_id`.
   In a SQL function a column named `org_id` would silently win over the parameter.
3. **Revoke, then grant.** PostgreSQL lets everyone execute a new function, and a Supabase
   project may also grant `anon` directly, so revoking from `public` alone is not enough.

```sql
-- Helper: is the calling user a member of this organization?
create or replace function public.is_org_member(org_id uuid)
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select exists (
    select 1
    from public.members as m
    where m.organization_id = is_org_member.org_id
      and m.user_id = (select auth.uid())
  );
$$;

-- Helper: is the calling user an owner or admin of this organization?
create or replace function public.is_org_admin(org_id uuid)
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select exists (
    select 1
    from public.members as m
    where m.organization_id = is_org_admin.org_id
      and m.user_id = (select auth.uid())
      and m.role in ('owner', 'admin')
  );
$$;

-- Helper: is the calling user an owner of this organization?
create or replace function public.is_org_owner(org_id uuid)
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select exists (
    select 1
    from public.members as m
    where m.organization_id = is_org_owner.org_id
      and m.user_id = (select auth.uid())
      and m.role = 'owner'
  );
$$;

-- Functions are executable by PUBLIC by default, and Supabase projects can also
-- grant EXECUTE to anon directly. Revoke both, then grant only signed-in users.
revoke execute on function public.is_org_member(uuid), public.is_org_admin(uuid),
  public.is_org_owner(uuid)
  from public, anon;
grant execute on function public.is_org_member(uuid), public.is_org_admin(uuid),
  public.is_org_owner(uuid)
  to authenticated;
```

## Table policies

Inside a policy subquery a bare column name binds to the inner table first. Qualify every
outer column (`organizations.id`, `tasks.project_id`). Each policy names `authenticated`, so
a signed-out request returns no rows and never calls a helper.

```sql
-- Organizations RLS
alter table public.organizations enable row level security;

create policy "Users read own orgs"
  on public.organizations for select to authenticated
  using (public.is_org_member(organizations.id));

create policy "Authenticated users create orgs"
  on public.organizations for insert to authenticated
  with check ((select auth.uid()) is not null);

create policy "Admins update orgs"
  on public.organizations for update to authenticated
  using (public.is_org_admin(organizations.id))
  with check (public.is_org_admin(organizations.id));

-- Qualify organizations.id. A bare "id" here resolves to members.id.
create policy "Owners delete orgs"
  on public.organizations for delete to authenticated
  using (public.is_org_owner(organizations.id));

-- Members RLS
alter table public.members enable row level security;

create policy "Members view org roster"
  on public.members for select to authenticated
  using (public.is_org_member(members.organization_id));

-- Only an owner may create, change or remove an owner row. Without this an admin
-- could promote themselves and then delete the organization.
create policy "Admins manage members"
  on public.members for all to authenticated
  using (
    public.is_org_owner(members.organization_id)
    or (public.is_org_admin(members.organization_id) and members.role is distinct from 'owner')
  )
  with check (
    public.is_org_owner(members.organization_id)
    or (public.is_org_admin(members.organization_id) and members.role is distinct from 'owner')
  );

-- Projects RLS
alter table public.projects enable row level security;

create policy "Members view projects"
  on public.projects for select to authenticated
  using (public.is_org_member(projects.organization_id));

create policy "Admins manage projects"
  on public.projects for all to authenticated
  using (public.is_org_admin(projects.organization_id))
  with check (public.is_org_admin(projects.organization_id));

-- Tasks RLS
alter table public.tasks enable row level security;

create policy "Members view tasks"
  on public.tasks for select to authenticated
  using (
    exists (
      select 1 from public.projects as p
      where p.id = tasks.project_id
        and public.is_org_member(p.organization_id)
    )
  );

create policy "Members create tasks"
  on public.tasks for insert to authenticated
  with check (
    exists (
      select 1 from public.projects as p
      where p.id = tasks.project_id
        and public.is_org_member(p.organization_id)
    )
  );

create policy "Assignee or admin updates tasks"
  on public.tasks for update to authenticated
  using (
    tasks.assigned_to = (select auth.uid())
    or exists (
      select 1 from public.projects as p
      where p.id = tasks.project_id
        and public.is_org_admin(p.organization_id)
    )
  )
  with check (
    exists (
      select 1 from public.projects as p
      where p.id = tasks.project_id
        and public.is_org_member(p.organization_id)
    )
  );
```

**RLS policy naming convention:** Use short, descriptive names that state who and what
action: `"Users read own"`, `"Admins manage members"`, `"Assignee updates tasks"`.

## Creating the first owner

These policies let a signed-in user insert an organization but not its first owner row: no
one is an admin of it yet. Create both rows in one server-side transaction, using a trusted
backend role or a separately reviewed function. Do not loosen the `members` policy.

## Verify before deploying

Test as ordinary roles, never as the table owner or a service role:

| Case | Expected |
| --- | --- |
| `anon` executes a helper | `permission denied for function` |
| An owner of A who is a member of B deletes B, even after changing their own `members.id` | 0 rows |
| An owner deletes their own organization | 1 row |
| An admin changes their own role to `owner` | row-level security error |
| An assignee moves a task to another organization's project | row-level security error |
