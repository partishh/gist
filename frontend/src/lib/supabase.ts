import { createClient, type SupabaseClient } from '@supabase/supabase-js'

let cachedClient: SupabaseClient | null = null
let initPromise: Promise<SupabaseClient | null> | null = null

function buildClient(url: string, anonKey: string): SupabaseClient {
  return createClient(url, anonKey, {
    auth: {
      persistSession: true,
      autoRefreshToken: true,
      detectSessionInUrl: true,
      flowType: 'pkce',
    },
  })
}

export async function getSupabaseClient(): Promise<SupabaseClient | null> {
  if (cachedClient) return cachedClient

  const envUrl = String(import.meta.env.VITE_SUPABASE_URL || '').trim()
  const envAnon = String(import.meta.env.VITE_SUPABASE_ANON_KEY || '').trim()
  if (envUrl && envAnon) {
    cachedClient = buildClient(envUrl, envAnon)
    return cachedClient
  }

  if (!initPromise) {
    initPromise = (async () => {
      try {
        const res = await fetch('/api/auth/config')
        if (!res.ok) return null
        const data = (await res.json()) as {
          enabled?: boolean
          supabase_url?: string
          supabase_anon_key?: string
        }
        if (data.enabled && data.supabase_url && data.supabase_anon_key) {
          cachedClient = buildClient(data.supabase_url, data.supabase_anon_key)
          return cachedClient
        }
      } catch {
        // Offline or backend unavailable
      }
      return null
    })()
  }

  return initPromise
}
