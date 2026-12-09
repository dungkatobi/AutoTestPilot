-- =============================================================================
-- TestPilot AI - Initial Supabase PostgreSQL Schema
-- Migration: 001_initial_schema.sql
-- =============================================================================

-- Enable pgcrypto for gen_random_uuid() if not already enabled
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- -----------------------------------------------------------------------------
-- Utility: automatic updated_at timestamp trigger
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
  NEW.updated_at = now();
  RETURN NEW;
END;
$$;

-- -----------------------------------------------------------------------------
-- 1. projects
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.projects (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  name text NOT NULL,
  description text,
  base_url text,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_projects_user_id ON public.projects(user_id);
CREATE INDEX IF NOT EXISTS idx_projects_created_at ON public.projects(created_at DESC);

CREATE TRIGGER trg_projects_updated_at
  BEFORE UPDATE ON public.projects
  FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

ALTER TABLE public.projects ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can manage their own projects"
  ON public.projects
  FOR ALL
  USING (auth.uid() = user_id)
  WITH CHECK (auth.uid() = user_id);

-- -----------------------------------------------------------------------------
-- 2. ai_provider_configs (BYOK encrypted provider settings)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.ai_provider_configs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  provider text NOT NULL CHECK (provider IN ('gemini', 'openai', 'custom')),
  model_name text NOT NULL,
  base_url text,
  encrypted_api_key text NOT NULL,
  is_default boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_ai_provider_configs_user_id ON public.ai_provider_configs(user_id);
CREATE INDEX IF NOT EXISTS idx_ai_provider_configs_user_default ON public.ai_provider_configs(user_id, is_default);

CREATE TRIGGER trg_ai_provider_configs_updated_at
  BEFORE UPDATE ON public.ai_provider_configs
  FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

ALTER TABLE public.ai_provider_configs ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can manage their own AI provider configs"
  ON public.ai_provider_configs
  FOR ALL
  USING (auth.uid() = user_id)
  WITH CHECK (auth.uid() = user_id);

-- -----------------------------------------------------------------------------
-- 3. requirements
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.requirements (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  project_id uuid NOT NULL REFERENCES public.projects(id) ON DELETE CASCADE,
  user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  title text NOT NULL,
  source_type text NOT NULL DEFAULT 'text' CHECK (source_type IN ('text', 'pdf', 'docx', 'xlsx', 'csv')),
  file_name text,
  raw_content text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_requirements_project_id ON public.requirements(project_id);
CREATE INDEX IF NOT EXISTS idx_requirements_user_id ON public.requirements(user_id);

CREATE TRIGGER trg_requirements_updated_at
  BEFORE UPDATE ON public.requirements
  FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

ALTER TABLE public.requirements ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can manage their own requirements"
  ON public.requirements
  FOR ALL
  USING (auth.uid() = user_id)
  WITH CHECK (auth.uid() = user_id);

-- -----------------------------------------------------------------------------
-- 4. api_specs
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.api_specs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  project_id uuid NOT NULL REFERENCES public.projects(id) ON DELETE CASCADE,
  user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  name text NOT NULL,
  spec_format text NOT NULL DEFAULT 'openapi_json' CHECK (spec_format IN ('openapi_json', 'openapi_yaml', 'manual')),
  raw_spec text NOT NULL,
  parsed_endpoints jsonb NOT NULL DEFAULT '[]'::jsonb,
  base_url text,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_api_specs_project_id ON public.api_specs(project_id);
CREATE INDEX IF NOT EXISTS idx_api_specs_user_id ON public.api_specs(user_id);

CREATE TRIGGER trg_api_specs_updated_at
  BEFORE UPDATE ON public.api_specs
  FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

ALTER TABLE public.api_specs ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can manage their own API specs"
  ON public.api_specs
  FOR ALL
  USING (auth.uid() = user_id)
  WITH CHECK (auth.uid() = user_id);

-- -----------------------------------------------------------------------------
-- 5. test_cases
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.test_cases (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  project_id uuid NOT NULL REFERENCES public.projects(id) ON DELETE CASCADE,
  user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  requirement_id uuid REFERENCES public.requirements(id) ON DELETE SET NULL,
  api_spec_id uuid REFERENCES public.api_specs(id) ON DELETE SET NULL,
  case_key text,
  title text NOT NULL,
  description text,
  test_type text NOT NULL DEFAULT 'ui' CHECK (test_type IN ('ui', 'api', 'e2e', 'functional', 'negative', 'security')),
  priority text NOT NULL DEFAULT 'medium' CHECK (priority IN ('critical', 'high', 'medium', 'low')),
  status text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'ready', 'passed', 'failed', 'blocked', 'deprecated')),
  preconditions text,
  steps jsonb NOT NULL DEFAULT '[]'::jsonb,
  expected_result text,
  tags text[] NOT NULL DEFAULT '{}'::text[],
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_test_cases_project_id ON public.test_cases(project_id);
CREATE INDEX IF NOT EXISTS idx_test_cases_user_id ON public.test_cases(user_id);
CREATE INDEX IF NOT EXISTS idx_test_cases_requirement_id ON public.test_cases(requirement_id);
CREATE INDEX IF NOT EXISTS idx_test_cases_api_spec_id ON public.test_cases(api_spec_id);
CREATE INDEX IF NOT EXISTS idx_test_cases_status_priority ON public.test_cases(project_id, status, priority);

CREATE TRIGGER trg_test_cases_updated_at
  BEFORE UPDATE ON public.test_cases
  FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

ALTER TABLE public.test_cases ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can manage their own test cases"
  ON public.test_cases
  FOR ALL
  USING (auth.uid() = user_id)
  WITH CHECK (auth.uid() = user_id);

-- -----------------------------------------------------------------------------
-- 6. automation_scripts
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.automation_scripts (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  project_id uuid NOT NULL REFERENCES public.projects(id) ON DELETE CASCADE,
  user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  test_case_id uuid REFERENCES public.test_cases(id) ON DELETE SET NULL,
  api_spec_id uuid REFERENCES public.api_specs(id) ON DELETE SET NULL,
  name text NOT NULL,
  file_name text NOT NULL DEFAULT 'test.spec.ts',
  framework text NOT NULL DEFAULT 'playwright_ts',
  script_type text NOT NULL DEFAULT 'ui' CHECK (script_type IN ('ui', 'api')),
  code text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_automation_scripts_project_id ON public.automation_scripts(project_id);
CREATE INDEX IF NOT EXISTS idx_automation_scripts_user_id ON public.automation_scripts(user_id);
CREATE INDEX IF NOT EXISTS idx_automation_scripts_test_case_id ON public.automation_scripts(test_case_id);
CREATE INDEX IF NOT EXISTS idx_automation_scripts_api_spec_id ON public.automation_scripts(api_spec_id);

CREATE TRIGGER trg_automation_scripts_updated_at
  BEFORE UPDATE ON public.automation_scripts
  FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

ALTER TABLE public.automation_scripts ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can manage their own automation scripts"
  ON public.automation_scripts
  FOR ALL
  USING (auth.uid() = user_id)
  WITH CHECK (auth.uid() = user_id);

-- -----------------------------------------------------------------------------
-- 7. test_runs
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.test_runs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  project_id uuid NOT NULL REFERENCES public.projects(id) ON DELETE CASCADE,
  user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  script_id uuid NOT NULL REFERENCES public.automation_scripts(id) ON DELETE CASCADE,
  status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'running', 'passed', 'failed', 'error', 'timeout')),
  duration_ms integer,
  stdout text,
  stderr text,
  error_message text,
  screenshots jsonb NOT NULL DEFAULT '[]'::jsonb,
  report_json jsonb,
  started_at timestamptz,
  completed_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_test_runs_project_id ON public.test_runs(project_id);
CREATE INDEX IF NOT EXISTS idx_test_runs_user_id ON public.test_runs(user_id);
CREATE INDEX IF NOT EXISTS idx_test_runs_script_id ON public.test_runs(script_id);
CREATE INDEX IF NOT EXISTS idx_test_runs_created_at ON public.test_runs(created_at DESC);

ALTER TABLE public.test_runs ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can manage their own test runs"
  ON public.test_runs
  FOR ALL
  USING (auth.uid() = user_id)
  WITH CHECK (auth.uid() = user_id);

-- -----------------------------------------------------------------------------
-- 8. export_logs
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.export_logs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  project_id uuid NOT NULL REFERENCES public.projects(id) ON DELETE CASCADE,
  user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  export_format text NOT NULL DEFAULT 'xlsx' CHECK (export_format IN ('xlsx', 'csv', 'json', 'spec_ts')),
  file_name text NOT NULL,
  record_count integer NOT NULL DEFAULT 0,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_export_logs_project_id ON public.export_logs(project_id);
CREATE INDEX IF NOT EXISTS idx_export_logs_user_id ON public.export_logs(user_id);
CREATE INDEX IF NOT EXISTS idx_export_logs_created_at ON public.export_logs(created_at DESC);

ALTER TABLE public.export_logs ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can manage their own export logs"
  ON public.export_logs
  FOR ALL
  USING (auth.uid() = user_id)
  WITH CHECK (auth.uid() = user_id);
