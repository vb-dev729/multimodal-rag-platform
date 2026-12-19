-- ============================================================================
-- Migration 003: Private Supabase Storage Bucket & RLS Policies (`contextiq-files`)
-- ============================================================================
-- Execute manually in the Supabase SQL Editor.
-- Restricts all bucket access to `authenticated` users whose first folder
-- segment matches `auth.uid()::text` (<user_uuid>/<document_uuid>/<filename>).
-- ============================================================================

-- 1. Create the private bucket (idempotent)
INSERT INTO storage.buckets (id, name, public)
VALUES ('contextiq-files', 'contextiq-files', false)
ON CONFLICT (id) DO UPDATE
SET public = false;

-- 2. Storage RLS policies on storage.objects
--    (storage.objects has RLS enabled by default in Supabase)

DROP POLICY IF EXISTS contextiq_files_select_own ON storage.objects;
CREATE POLICY contextiq_files_select_own ON storage.objects
    FOR SELECT TO authenticated
    USING (
        bucket_id = 'contextiq-files'
        AND (storage.foldername(name))[1] = auth.uid()::text
    );

DROP POLICY IF EXISTS contextiq_files_insert_own ON storage.objects;
CREATE POLICY contextiq_files_insert_own ON storage.objects
    FOR INSERT TO authenticated
    WITH CHECK (
        bucket_id = 'contextiq-files'
        AND (storage.foldername(name))[1] = auth.uid()::text
    );

DROP POLICY IF EXISTS contextiq_files_update_own ON storage.objects;
CREATE POLICY contextiq_files_update_own ON storage.objects
    FOR UPDATE TO authenticated
    USING (
        bucket_id = 'contextiq-files'
        AND (storage.foldername(name))[1] = auth.uid()::text
    )
    WITH CHECK (
        bucket_id = 'contextiq-files'
        AND (storage.foldername(name))[1] = auth.uid()::text
    );

DROP POLICY IF EXISTS contextiq_files_delete_own ON storage.objects;
CREATE POLICY contextiq_files_delete_own ON storage.objects
    FOR DELETE TO authenticated
    USING (
        bucket_id = 'contextiq-files'
        AND (storage.foldername(name))[1] = auth.uid()::text
    );
