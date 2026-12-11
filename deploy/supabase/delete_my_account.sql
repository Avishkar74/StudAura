-- Lets a signed-in user delete their own Supabase sign-in account (Settings > Delete account).
-- App data is erased first by the backend (DELETE /api/v1/me); this removes the auth user.
-- Applied to the Supabase project once; Alembic manages only the app's own tables.
create or replace function public.delete_my_account()
returns void
language sql
security definer
set search_path = ''
as $$
  delete from auth.users where id = auth.uid();
$$;

revoke all on function public.delete_my_account() from public, anon;
grant execute on function public.delete_my_account() to authenticated;
