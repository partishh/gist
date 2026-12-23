import type { SupabaseClient } from '@supabase/supabase-js'
import type { LocalWorkspace, TelegramConfig } from './localStore'
import type { MonitoredGroup, PulseUpdate } from '../types'

export interface CloudWorkspaceRow {
  user_id: string
  timezone: string
  credentials: {
    gemini_api_key?: string
    telegram?: Partial<TelegramConfig>
  }
  groups: MonitoredGroup[]
  updates: PulseUpdate[]
  last_synced_at: string
  last_error: string
  last_sync_status: string
  background_sync_enabled: boolean
  updated_at?: string
}

export function rowToLocalWorkspace(
  row: Partial<CloudWorkspaceRow>,
  fallback: LocalWorkspace
): LocalWorkspace {
  const creds = row.credentials && typeof row.credentials === 'object' ? row.credentials : {}
  const tg = creds.telegram && typeof creds.telegram === 'object' ? creds.telegram : {}
  return {
    timezone: typeof row.timezone === 'string' && row.timezone ? row.timezone : fallback.timezone,
    geminiApiKey:
      typeof creds.gemini_api_key === 'string' ? creds.gemini_api_key : fallback.geminiApiKey,
    telegram: {
      apiId: typeof tg.apiId === 'number' ? tg.apiId : fallback.telegram.apiId,
      apiHash: typeof tg.apiHash === 'string' ? tg.apiHash : fallback.telegram.apiHash,
      sessionString:
        typeof tg.sessionString === 'string' ? tg.sessionString : fallback.telegram.sessionString,
      phoneHint: typeof tg.phoneHint === 'string' ? tg.phoneHint : fallback.telegram.phoneHint,
      displayName:
        typeof tg.displayName === 'string' ? tg.displayName : fallback.telegram.displayName,
    },
    groups: Array.isArray(row.groups) ? row.groups : fallback.groups,
    updates: Array.isArray(row.updates) ? row.updates : fallback.updates,
    lastSyncedAt:
      typeof row.last_synced_at === 'string' ? row.last_synced_at : fallback.lastSyncedAt,
    lastError: typeof row.last_error === 'string' ? row.last_error : fallback.lastError,
    lastSyncStatus:
      typeof row.last_sync_status === 'string' ? row.last_sync_status : fallback.lastSyncStatus,
    lastVisitAt: fallback.lastVisitAt,
  }
}

export async function fetchCloudSyncTimestamp(
  client: SupabaseClient,
  userId: string
): Promise<string | null> {
  const { data, error } = await client
    .from('user_workspaces')
    .select('last_synced_at')
    .eq('user_id', userId)
    .maybeSingle()

  if (error) {
    throw error
  }
  return data ? String(data.last_synced_at || '') : null
}

export async function fetchCloudWorkspace(
  client: SupabaseClient,
  userId: string
): Promise<{ exists: boolean; row: CloudWorkspaceRow | null }> {
  const { data, error } = await client
    .from('user_workspaces')
    .select(
      'user_id, timezone, credentials, groups, updates, last_synced_at, last_error, last_sync_status, background_sync_enabled, updated_at'
    )
    .eq('user_id', userId)
    .maybeSingle()

  if (error) {
    throw error
  }
  if (!data) {
    return { exists: false, row: null }
  }
  return { exists: true, row: data as CloudWorkspaceRow }
}

export async function saveCloudWorkspace(
  client: SupabaseClient,
  userId: string,
  ws: LocalWorkspace
): Promise<void> {
  const payload = {
    user_id: userId,
    timezone: ws.timezone || 'Asia/Kolkata',
    credentials: {
      gemini_api_key: ws.geminiApiKey || '',
      telegram: ws.telegram,
    },
    groups: ws.groups,
    updates: ws.updates,
    last_synced_at: ws.lastSyncedAt || '',
    last_error: ws.lastError || '',
    last_sync_status: ws.lastSyncStatus || 'Not synced yet',
    background_sync_enabled: true,
  }

  const { error } = await client
    .from('user_workspaces')
    .upsert(payload, { onConflict: 'user_id' })

  if (error) {
    throw error
  }
}
