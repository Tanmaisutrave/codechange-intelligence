import { GitBranch } from 'lucide-react';
import { useSearchParams } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';

const OAUTH_ERRORS: Record<string, string> = {
  github_authorization_denied: 'GitHub authorization was cancelled.',
  invalid_oauth_state: 'The sign-in request could not be verified. Please try again.',
  github_token_exchange_failed: 'GitHub could not complete sign-in. Please try again.',
  github_profile_failed: 'GitHub profile information could not be retrieved.',
  github_oauth_failed: 'GitHub sign-in failed. Please try again.',
  github_oauth_not_configured: 'GitHub sign-in is not configured on this server.',
};

export function LoginPage() {
  const { login } = useAuth();
  const [searchParams] = useSearchParams();
  const errorCode = searchParams.get('error');

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#F3F1E8] px-4 py-10 text-[#191A17]">
      <section className="w-full max-w-md border border-[#D8D4C8] bg-[#EAE7DC]/35 p-6 shadow-[0_20px_60px_rgba(25,26,23,0.08)] sm:p-8">
        <p className="font-[var(--font-mono-label)] text-[10px] tracking-[0.18em] text-[#C65E3D] uppercase">
          Secure workspace
        </p>
        <h1 className="mt-3 font-[var(--font-serif)] text-4xl leading-tight">
          Sign in to CodeChange Intelligence
        </h1>
        <p className="mt-3 text-[13.5px] leading-6 text-[#77766F]">
          Authenticate with GitHub to access repository analysis and model insights.
        </p>
        {errorCode && (
          <p role="alert" className="mt-5 border border-[#D95749]/40 bg-[#D95749]/10 px-3.5 py-3 text-[12.5px] text-[#A43A2F]">
            {OAUTH_ERRORS[errorCode] ?? 'GitHub sign-in failed. Please try again.'}
          </p>
        )}
        <button
          type="button"
          onClick={login}
          className="mt-6 inline-flex min-h-11 w-full cursor-pointer items-center justify-center gap-2.5 border border-[#191A17] bg-[#191A17] px-4 text-[13px] font-medium text-[#F3F1E8] transition-colors hover:border-[#C65E3D] hover:bg-[#C65E3D]"
        >
          <GitBranch className="h-4 w-4" />
          Continue with GitHub
        </button>
        <p className="mt-4 text-center font-[var(--font-mono-label)] text-[9.5px] leading-5 text-[#77766F]">
          Minimal permission: read user profile only
        </p>
      </section>
    </main>
  );
}
