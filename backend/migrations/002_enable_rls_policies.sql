-- ============================================================================
-- Migration 002: Enable Row-Level Security (RLS) policies for `app_user`
-- ============================================================================
-- Ownership rules:
--   - documents:       direct `user_id` ownership
--   - conversations:   direct `user_id` ownership
--   - document_chunks: ownership via `documents.id`
--   - document_images: ownership via `documents.id` (nullable document_id denied)
--   - messages:        ownership via `conversations.id`
--
-- Missing/empty `app.current_user_id` resolves to NULL via NULLIF(..., ''),
-- which evaluates to FALSE/UNKNOWN in PostgreSQL policies (fail-closed).
-- ============================================================================

-- Ensure RLS is enabled on all five tables
ALTER TABLE public.documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.document_chunks ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.document_images ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.conversations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.messages ENABLE ROW LEVEL SECURITY;

-- ============================================================================
-- 1. public.documents (direct user_id)
-- ============================================================================
DROP POLICY IF EXISTS documents_select_own ON public.documents;
CREATE POLICY documents_select_own ON public.documents
    FOR SELECT TO app_user
    USING (
        user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
    );

DROP POLICY IF EXISTS documents_insert_own ON public.documents;
CREATE POLICY documents_insert_own ON public.documents
    FOR INSERT TO app_user
    WITH CHECK (
        user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
    );

DROP POLICY IF EXISTS documents_update_own ON public.documents;
CREATE POLICY documents_update_own ON public.documents
    FOR UPDATE TO app_user
    USING (
        user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
    )
    WITH CHECK (
        user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
    );

DROP POLICY IF EXISTS documents_delete_own ON public.documents;
CREATE POLICY documents_delete_own ON public.documents
    FOR DELETE TO app_user
    USING (
        user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
    );

-- ============================================================================
-- 2. public.conversations (direct user_id)
-- ============================================================================
DROP POLICY IF EXISTS conversations_select_own ON public.conversations;
CREATE POLICY conversations_select_own ON public.conversations
    FOR SELECT TO app_user
    USING (
        user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
    );

DROP POLICY IF EXISTS conversations_insert_own ON public.conversations;
CREATE POLICY conversations_insert_own ON public.conversations
    FOR INSERT TO app_user
    WITH CHECK (
        user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
    );

DROP POLICY IF EXISTS conversations_update_own ON public.conversations;
CREATE POLICY conversations_update_own ON public.conversations
    FOR UPDATE TO app_user
    USING (
        user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
    )
    WITH CHECK (
        user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
    );

DROP POLICY IF EXISTS conversations_delete_own ON public.conversations;
CREATE POLICY conversations_delete_own ON public.conversations
    FOR DELETE TO app_user
    USING (
        user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
    );

-- ============================================================================
-- 3. public.document_chunks (ownership via documents)
-- ============================================================================
DROP POLICY IF EXISTS document_chunks_select_own ON public.document_chunks;
CREATE POLICY document_chunks_select_own ON public.document_chunks
    FOR SELECT TO app_user
    USING (
        EXISTS (
            SELECT 1 FROM public.documents d
            WHERE d.id = document_chunks.document_id
              AND d.user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
        )
    );

DROP POLICY IF EXISTS document_chunks_insert_own ON public.document_chunks;
CREATE POLICY document_chunks_insert_own ON public.document_chunks
    FOR INSERT TO app_user
    WITH CHECK (
        EXISTS (
            SELECT 1 FROM public.documents d
            WHERE d.id = document_chunks.document_id
              AND d.user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
        )
    );

DROP POLICY IF EXISTS document_chunks_update_own ON public.document_chunks;
CREATE POLICY document_chunks_update_own ON public.document_chunks
    FOR UPDATE TO app_user
    USING (
        EXISTS (
            SELECT 1 FROM public.documents d
            WHERE d.id = document_chunks.document_id
              AND d.user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
        )
    )
    WITH CHECK (
        EXISTS (
            SELECT 1 FROM public.documents d
            WHERE d.id = document_chunks.document_id
              AND d.user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
        )
    );

DROP POLICY IF EXISTS document_chunks_delete_own ON public.document_chunks;
CREATE POLICY document_chunks_delete_own ON public.document_chunks
    FOR DELETE TO app_user
    USING (
        EXISTS (
            SELECT 1 FROM public.documents d
            WHERE d.id = document_chunks.document_id
              AND d.user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
        )
    );

-- ============================================================================
-- 4. public.document_images (ownership via documents; NULL document_id denied)
-- ============================================================================
DROP POLICY IF EXISTS document_images_select_own ON public.document_images;
CREATE POLICY document_images_select_own ON public.document_images
    FOR SELECT TO app_user
    USING (
        document_id IS NOT NULL
        AND EXISTS (
            SELECT 1 FROM public.documents d
            WHERE d.id = document_images.document_id
              AND d.user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
        )
    );

DROP POLICY IF EXISTS document_images_insert_own ON public.document_images;
CREATE POLICY document_images_insert_own ON public.document_images
    FOR INSERT TO app_user
    WITH CHECK (
        document_id IS NOT NULL
        AND EXISTS (
            SELECT 1 FROM public.documents d
            WHERE d.id = document_images.document_id
              AND d.user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
        )
    );

DROP POLICY IF EXISTS document_images_update_own ON public.document_images;
CREATE POLICY document_images_update_own ON public.document_images
    FOR UPDATE TO app_user
    USING (
        document_id IS NOT NULL
        AND EXISTS (
            SELECT 1 FROM public.documents d
            WHERE d.id = document_images.document_id
              AND d.user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
        )
    )
    WITH CHECK (
        document_id IS NOT NULL
        AND EXISTS (
            SELECT 1 FROM public.documents d
            WHERE d.id = document_images.document_id
              AND d.user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
        )
    );

DROP POLICY IF EXISTS document_images_delete_own ON public.document_images;
CREATE POLICY document_images_delete_own ON public.document_images
    FOR DELETE TO app_user
    USING (
        document_id IS NOT NULL
        AND EXISTS (
            SELECT 1 FROM public.documents d
            WHERE d.id = document_images.document_id
              AND d.user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
        )
    );

-- ============================================================================
-- 5. public.messages (ownership via conversations)
-- ============================================================================
DROP POLICY IF EXISTS messages_select_own ON public.messages;
CREATE POLICY messages_select_own ON public.messages
    FOR SELECT TO app_user
    USING (
        EXISTS (
            SELECT 1 FROM public.conversations c
            WHERE c.id = messages.conversation_id
              AND c.user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
        )
    );

DROP POLICY IF EXISTS messages_insert_own ON public.messages;
CREATE POLICY messages_insert_own ON public.messages
    FOR INSERT TO app_user
    WITH CHECK (
        EXISTS (
            SELECT 1 FROM public.conversations c
            WHERE c.id = messages.conversation_id
              AND c.user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
        )
    );

DROP POLICY IF EXISTS messages_update_own ON public.messages;
CREATE POLICY messages_update_own ON public.messages
    FOR UPDATE TO app_user
    USING (
        EXISTS (
            SELECT 1 FROM public.conversations c
            WHERE c.id = messages.conversation_id
              AND c.user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
        )
    )
    WITH CHECK (
        EXISTS (
            SELECT 1 FROM public.conversations c
            WHERE c.id = messages.conversation_id
              AND c.user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
        )
    );

DROP POLICY IF EXISTS messages_delete_own ON public.messages;
CREATE POLICY messages_delete_own ON public.messages
    FOR DELETE TO app_user
    USING (
        EXISTS (
            SELECT 1 FROM public.conversations c
            WHERE c.id = messages.conversation_id
              AND c.user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
        )
    );
