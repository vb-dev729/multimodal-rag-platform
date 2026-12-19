
-- ============================================================================
-- Migration 001: Create and harden least-privilege PostgreSQL role app_user
-- ============================================================================
-- IMPORTANT:
-- 1. Generate a strong password locally.
-- 2. Replace the password placeholder below before execution.
-- 3. Never commit the real password to GitHub.
-- ============================================================================

DO $$
DECLARE
    v_password TEXT := 'REPLACE_WITH_STRONG_GENERATED_PASSWORD';
    v_parent_role TEXT;
    v_owned_tables TEXT;
    v_public_table_grants TEXT;
BEGIN

    -- 1. Validate password
    IF v_password = 'REPLACE_WITH_STRONG_GENERATED_PASSWORD'
       OR length(trim(v_password)) < 16 THEN

        RAISE EXCEPTION
            'Replace v_password with a strong generated password (>= 16 characters).';
    END IF;

    -- 2. Create or update app_user
    IF NOT EXISTS (
        SELECT 1
        FROM pg_roles
        WHERE rolname = 'app_user'
    ) THEN

        EXECUTE format(
            'CREATE ROLE app_user WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS NOINHERIT PASSWORD %L',
            v_password
        );

    ELSE

        EXECUTE format(
            'ALTER ROLE app_user WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS NOINHERIT PASSWORD %L',
            v_password
        );

    END IF;

    -- 3. Remove outgoing memberships held by app_user only
    FOR v_parent_role IN
        SELECT r.rolname
        FROM pg_auth_members m
        JOIN pg_roles r ON m.roleid = r.oid
        JOIN pg_roles u ON m.member = u.oid
        WHERE u.rolname = 'app_user'
    LOOP

        EXECUTE format(
            'REVOKE %I FROM app_user',
            v_parent_role
        );

    END LOOP;

    -- 4. Ensure app_user does not own application tables
    SELECT string_agg(tablename, ', ' ORDER BY tablename)
    INTO v_owned_tables
    FROM pg_tables
    WHERE schemaname = 'public'
      AND tablename IN (
          'documents',
          'document_chunks',
          'document_images',
          'conversations',
          'messages'
      )
      AND tableowner = 'app_user';

    IF v_owned_tables IS NOT NULL THEN

        RAISE EXCEPTION
            'app_user owns protected tables: %. Reassign ownership before enabling RLS.',
            v_owned_tables;

    END IF;

    -- 5. Check PUBLIC table privileges
    SELECT string_agg(
        table_name || ' (' || privilege_type || ')',
        ', '
        ORDER BY table_name, privilege_type
    )
    INTO v_public_table_grants
    FROM information_schema.role_table_grants
    WHERE table_schema = 'public'
      AND grantee = 'PUBLIC'
      AND table_name IN (
          'documents',
          'document_chunks',
          'document_images',
          'conversations',
          'messages'
      )
      AND privilege_type IN (
          'SELECT',
          'INSERT',
          'UPDATE',
          'DELETE'
      );

    IF v_public_table_grants IS NOT NULL THEN

        RAISE EXCEPTION
            'PUBLIC holds DML privileges on protected tables: %. Review and resolve separately.',
            v_public_table_grants;

    END IF;

    -- 6. Check effective schema CREATE privilege
    IF has_schema_privilege(
        'app_user',
        'public',
        'CREATE'
    ) THEN

        RAISE NOTICE
            'app_user effectively has CREATE on schema public. Review the source of this privilege before activation.';

    END IF;

    -- 7. Reset direct database privileges
    EXECUTE format(
        'REVOKE ALL ON DATABASE %I FROM app_user',
        current_database()
    );

    EXECUTE format(
        'GRANT CONNECT ON DATABASE %I TO app_user',
        current_database()
    );

    -- 8. Check effective TEMP privilege
    IF has_database_privilege(
        'app_user',
        current_database(),
        'TEMP'
    ) THEN

        RAISE NOTICE
            'app_user effectively has TEMP on this database. Review the source of this privilege before activation.';

    END IF;

END
$$;

-- ============================================================================
-- 9. Reset direct schema, table and sequence privileges
-- ============================================================================

REVOKE ALL ON ALL TABLES IN SCHEMA public FROM app_user;

REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM app_user;

REVOKE ALL ON SCHEMA public FROM app_user;

-- ============================================================================
-- 10. Grant minimum required permissions
-- ============================================================================

GRANT USAGE ON SCHEMA public TO app_user;

GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE
    public.documents,
    public.document_chunks,
    public.document_images,
    public.conversations,
    public.messages
TO app_user;
