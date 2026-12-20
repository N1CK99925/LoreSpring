import { useEffect } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'

export default function AuthCallback() {
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()

  useEffect(() => {
    // The API puts the token in the fragment (#token=...) so it never reaches a server log or Referer header.
    // The query form is still read so a backend that has not been redeployed yet keeps working.
    const token = new URLSearchParams(window.location.hash.slice(1)).get('token') ?? searchParams.get('token')
    if (window.location.hash || searchParams.has('token')) {
      window.history.replaceState(null, '', window.location.pathname)
    }
    if (token) {
      localStorage.setItem('access_token', token)
      navigate('/dashboard')
    } else if (!localStorage.getItem('access_token')) {
      // StrictMode runs this effect twice in development: the second run finds no token in the URL
      // because the first one already saved it and cleared the hash. Only go to /login if none was saved.
      navigate('/login')
    }
  }, [searchParams, navigate])

  return (
    <div className="flex min-h-[100dvh] items-center justify-center bg-[#F4EFE4]">
      <div className="text-center">
        <div className="mb-4 h-8 w-8 animate-spin rounded-full border-2 border-emerald-800 border-t-transparent mx-auto" />
        <p className="font-mono text-[10px] uppercase tracking-[0.22em] text-[#A49C8B]">
          Signing you in…
        </p>
      </div>
    </div>
  )
}
