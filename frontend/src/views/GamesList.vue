<template>
  <div class="container">
    <div class="list-header mb-3">
      <div class="list-header-top">
        <div class="collection-heading-copy">
          <p class="collection-kicker">Personal library</p>
          <h1>My Collection</h1>
          <p class="collection-summary">{{ collectionSummary }}</p>
        </div>
        <div class="list-header-actions">
          <router-link to="/care" class="care-link" title="Review collection details">
            <span>Collection Care</span>
            <strong>{{ careCount }}</strong>
          </router-link>
          <span
            v-if="isBetaRelease"
            class="beta-badge"
            role="note"
            tabindex="0"
            :title="betaTooltip"
            :aria-label="betaTooltip"
          >
            <span class="beta-badge-dot" aria-hidden="true"></span>
            <span>BETA</span>
          </span>
        </div>
      </div>
      <div class="filters">
        <input
          v-model="search"
          placeholder="Search collection..."
          class="search-input"
        />
        <select v-model="selectedPlatform" class="filter-select">
          <option value="">All Platforms ({{ games.length }})</option>
          <option v-for="p in platforms" :key="p.id" :value="p.id">
            {{ p.name }} ({{ platformCounts[p.id] || 0 }})
          </option>
        </select>
        <select v-model="selectedType" class="filter-select">
          <option value="">All Types</option>
          <option value="game">🎮 Games</option>
          <option value="console">🖥️ Consoles</option>
          <option value="accessory">🕹️ Accessories</option>
          <option value="figure">🧸 Figures</option>
          <option value="comic">📚 Comics</option>
          <option value="funko">🍿 Funko Pops</option>
          <option value="misc">📦 Misc</option>
        </select>
        <select v-model="selectedPlayStatus" class="filter-select" aria-label="Play status">
          <option value="">All Play Statuses</option>
          <option value="backlog">Backlog ({{ playStatusCounts.backlog || 0 }})</option>
          <option value="playing">Playing ({{ playStatusCounts.playing || 0 }})</option>
          <option value="completed">Completed ({{ playStatusCounts.completed || 0 }})</option>
          <option value="abandoned">Abandoned ({{ playStatusCounts.abandoned || 0 }})</option>
          <option value="none">Not set ({{ playStatusCounts.none || 0 }})</option>
        </select>
        <select v-model="sortBy" class="filter-select">
          <option value="name_asc">Sort: Name A-Z</option>
          <option value="name_desc">Sort: Name Z-A</option>
          <option value="value_desc">Sort: Value High-Low</option>
          <option value="value_asc">Sort: Value Low-High</option>
          <option value="rating_desc">Sort: Personal Rating High-Low</option>
          <option value="rating_asc">Sort: Personal Rating Low-High</option>
          <option value="date_desc">Sort: Date Added Newest</option>
          <option value="date_asc">Sort: Date Added Oldest</option>
          <option value="platform_asc">Sort: Platform A-Z</option>
        </select>
      </div>
    </div>

    <div v-if="isBetaRelease && showBetaTransitionNotice" class="beta-transition-notice" role="status" aria-live="polite">
      <span class="beta-notice-icon" aria-hidden="true">!</span>
      <div class="beta-notice-copy">
        <strong>Beta version {{ BETA_RELEASE_VERSION }}</strong>
        <p>
          Beta may contain bugs and can update the database schema. Paths and environment variable names are unchanged.
          To roll back, stop the Beta container and restore the pre-Beta database and uploaded files at the same host paths
          before starting main. Do not use Beta's Restore screen for rollback; it migrates restored backups forward to the Beta schema. Do not start main against a Beta-migrated database; export changes made after the backup separately.
        </p>
      </div>
      <button type="button" class="beta-notice-dismiss" @click="dismissBetaTransitionNotice">
        I understand
      </button>
    </div>

    <div v-if="loading" class="loading">Loading games...</div>
    
    <div v-else-if="filteredGames.length === 0" class="empty">
      <h3>No games found</h3>
      <p>Add your first game or import from CSV</p>
    </div>

    <div v-else class="grid">
      <div v-for="game in filteredGames" :key="game.id" class="game-card">
        <div class="cover">
          <img
            v-if="coverSrc(game)"
            :src="coverSrc(game)"
            :alt="`${game.title} cover`"
            class="cover-image"
            @error="markBroken(game.id)"
          />
          <span v-else>{{ coverEmoji(game.item_type) }}</span>
        </div>
        <div class="info">
          <h3>{{ game.title }}</h3>
          <p class="text-muted">{{ game.platform_name }}</p>
          <div
            v-if="showRatingsOnCards && (Number(game.personal_rating) > 0 || scaleCommunityRating(game.community_rating) != null)"
            class="card-ratings"
          >
            <span
              v-if="Number(game.personal_rating) > 0"
              class="card-rating personal"
              :style="{ color: ratingColor(game.personal_rating) }"
            >★ {{ game.personal_rating }}/10</span>
            <span
              v-if="scaleCommunityRating(game.community_rating) != null"
              class="card-rating community"
              :style="{ color: ratingColor(scaleCommunityRating(game.community_rating)) }"
            >IGDB {{ scaleCommunityRating(game.community_rating) }}/10</span>
          </div>
          <div class="meta">
            <span v-if="game.condition" class="badge">{{ game.condition }}</span>
            <span v-if="game.completeness" class="badge">{{ game.completeness }}</span>
            <span v-if="game.item_type" class="badge type-badge">{{ typeLabel(game.item_type) }}</span>
            <span v-if="isActivePlayStatus(game.play_status)" class="badge play-status-badge">{{ playStatusLabel(game.play_status) }}</span>
          </div>
          <p v-if="game.current_value" class="value">€{{ game.current_value }}</p>
        </div>
        <router-link :to="`/game/${game.id}`" class="card-link"></router-link>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useGameStore } from '../stores/useGameStore'
import { coverEmoji, makeFallbackCoverDataUrl, needsAutoCover } from '../utils/coverFallback'
import { comparePersonalRating, isActivePlayStatus, playStatusLabel, ratingColor, scaleCommunityRating } from '../utils/playStatus'
import { settingsApi } from '../api'
import { storeToRefs } from 'pinia'
import {
  BETA_RELEASE_VERSION,
  IS_BETA_RELEASE,
  markBetaTransitionNoticeSeen,
  shouldShowBetaTransitionNotice,
} from '../utils/betaNotice.js'

const store = useGameStore()
const { collection: games, platforms, loading } = storeToRefs(store)

const search = ref('')
const selectedPlatform = ref('')
const selectedType = ref('')
const selectedPlayStatus = ref('')
const sortBy = ref('name_asc')
const brokenCoverIds = ref({})
const isBetaRelease = IS_BETA_RELEASE
const showBetaTransitionNotice = ref(false)
const showRatingsOnCards = ref(true)
const betaTooltip = `You are using Beta ${BETA_RELEASE_VERSION}. It may contain bugs. Main may not start with a Beta-migrated database; restore a pre-Beta backup to roll back safely.`

function dismissBetaTransitionNotice() {
  markBetaTransitionNoticeSeen()
  showBetaTransitionNotice.value = false
}

const filteredGames = computed(() => {
  const q = search.value.trim().toLowerCase()
  const filtered = games.value.filter(g => {
    const altText = Array.isArray(g.alt_titles_list)
      ? g.alt_titles_list.join(' ')
      : (typeof g.alt_titles === 'string' ? g.alt_titles : '')
    const haystack = `${g.title || ''} ${altText} ${g.platform_name || ''} ${g.location || ''}`.toLowerCase()
    const matchesSearch = !q || haystack.includes(q)
    const matchesPlatform = !selectedPlatform.value || String(g.platform_id) === String(selectedPlatform.value)
    const matchesType = !selectedType.value || g.item_type === selectedType.value
    const status = g.play_status || 'none'
    const matchesPlayStatus = !selectedPlayStatus.value || status === selectedPlayStatus.value
    return matchesSearch && matchesPlatform && matchesType && matchesPlayStatus
  })

  const sorted = [...filtered]
  sorted.sort((a, b) => compareGames(a, b, sortBy.value))
  return sorted
})

const playStatusCounts = computed(() => {
  const counts = { none: 0, backlog: 0, playing: 0, completed: 0, abandoned: 0 }
  for (const g of games.value) {
    const status = g.play_status && counts[g.play_status] !== undefined ? g.play_status : 'none'
    counts[status] += 1
  }
  return counts
})

const platformCounts = computed(() => {
  const counts = {}
  for (const g of games.value) {
    const key = g.platform_id
    if (key == null) continue
    counts[key] = (counts[key] || 0) + 1
  }
  return counts
})

const collectionSummary = computed(() => {
  const count = games.value.length
  const platformsCount = new Set(games.value.map((game) => game.platform_id).filter((id) => id != null)).size
  const trackedValue = games.value.reduce((total, game) => total + (safeNumber(game.current_value) ?? 0) * (safeNumber(game.quantity) ?? 1), 0)
  const itemsText = `${count} ${count === 1 ? 'item' : 'items'}`
  const platformsText = `${platformsCount} ${platformsCount === 1 ? 'platform' : 'platforms'}`
  return trackedValue > 0
    ? `${itemsText} across ${platformsText} · €${trackedValue.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} tracked value`
    : `${itemsText} across ${platformsText}`
})

const careCount = computed(() => games.value.filter((game) => !game.cover_url || safeNumber(game.current_value) == null).length)

function typeLabel(type) {
  const labels = {
    game: '🎮 Game',
    console: '🖥️ Console',
    accessory: '🕹️ Accessory',
    figure: '🧸 Figure',
    comic: '📚 Comic',
    funko: '🍿 Funko',
    manga: '📖 Manga',
    misc: '📦 Misc'
  }
  return labels[type] || type
}

function markBroken(id) {
  brokenCoverIds.value[id] = true
}

function coverSrc(game) {
  if (!game) return null
  if (game.cover_url && !brokenCoverIds.value[game.id]) return game.cover_url
  if (needsAutoCover(game.item_type)) return makeFallbackCoverDataUrl(game)
  return null
}

function safeNumber(value) {
  const n = Number(value)
  return Number.isFinite(n) ? n : null
}

function safeDate(value) {
  const ts = new Date(value).getTime()
  return Number.isFinite(ts) ? ts : null
}

function compareText(a, b) {
  return String(a || '').localeCompare(String(b || ''), undefined, { sensitivity: 'base' })
}

function compareGames(a, b, mode) {
  if (mode === 'name_desc') return compareText(b.title, a.title)
  if (mode === 'value_desc') {
    const av = safeNumber(a.current_value)
    const bv = safeNumber(b.current_value)
    if (av == null && bv == null) return compareText(a.title, b.title)
    if (av == null) return 1
    if (bv == null) return -1
    if (av !== bv) return bv - av
    return compareText(a.title, b.title)
  }
  if (mode === 'value_asc') {
    const av = safeNumber(a.current_value)
    const bv = safeNumber(b.current_value)
    if (av == null && bv == null) return compareText(a.title, b.title)
    if (av == null) return 1
    if (bv == null) return -1
    if (av !== bv) return av - bv
    return compareText(a.title, b.title)
  }
  if (mode === 'rating_desc' || mode === 'rating_asc') {
    const ratingCmp = comparePersonalRating(a, b, mode)
    if (ratingCmp !== 0) return ratingCmp
    return compareText(a.title, b.title)
  }
  if (mode === 'date_desc' || mode === 'date_asc') {
    const at = safeDate(a.created_at) ?? safeNumber(a.id) ?? 0
    const bt = safeDate(b.created_at) ?? safeNumber(b.id) ?? 0
    if (at !== bt) return mode === 'date_desc' ? bt - at : at - bt
    return compareText(a.title, b.title)
  }
  if (mode === 'platform_asc') {
    const platformCmp = compareText(a.platform_name, b.platform_name)
    if (platformCmp !== 0) return platformCmp
    return compareText(a.title, b.title)
  }
  return compareText(a.title, b.title)
}

onMounted(() => {
  showBetaTransitionNotice.value = shouldShowBetaTransitionNotice()
  store.load()
  settingsApi.info()
    .then((res) => {
      if (res.ok) showRatingsOnCards.value = res.data.show_ratings_on_cards !== false
    })
    .catch(() => {})
})
</script>

<style scoped>
/* ── Filter bar and collection heading ── */
.list-header {
  display: flex;
  flex-direction: column;
  gap: 0.9rem;
}

.list-header-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 1rem;
}

.collection-heading-copy {
  flex: 1;
  min-width: 0;
}

.list-header-actions {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  justify-content: flex-end;
  gap: 0.65rem;
  margin-left: auto;
}

.collection-heading h1 {
  margin: 0;
}

.beta-badge {
  display: inline-flex;
  flex: 0 0 auto;
  align-items: center;
  gap: 0.34rem;
  margin-top: 0.2rem;
  padding: 0.22rem 0.48rem;
  border: 1px solid rgba(239, 68, 68, 0.72);
  border-radius: 0.35rem;
  color: #fca5a5;
  background: rgba(127, 29, 29, 0.2);
  font-size: 0.66rem;
  font-weight: 800;
  letter-spacing: 0.09em;
  line-height: 1;
  cursor: help;
}

.beta-badge:focus-visible,
.beta-notice-dismiss:focus-visible {
  outline: 2px solid #f87171;
  outline-offset: 2px;
}

.beta-badge-dot {
  width: 0.42rem;
  height: 0.42rem;
  border-radius: 50%;
  background: #ef4444;
  box-shadow: 0 0 0.35rem rgba(239, 68, 68, 0.65);
}

.beta-transition-notice {
  display: flex;
  align-items: flex-start;
  gap: 0.72rem;
  margin: 0 0 1rem;
  padding: 0.8rem 0.95rem;
  border: 1px solid rgba(245, 158, 11, 0.38);
  border-radius: 0.75rem;
  color: var(--text);
  background: color-mix(in srgb, var(--surface) 90%, #92400e 10%);
}

.beta-notice-icon {
  display: grid;
  flex: 0 0 1.35rem;
  width: 1.35rem;
  height: 1.35rem;
  place-items: center;
  border-radius: 50%;
  color: #111827;
  background: #fbbf24;
  font-size: 0.82rem;
  font-weight: 900;
}

.beta-notice-copy {
  flex: 1;
  min-width: 0;
  font-size: 0.84rem;
}

.beta-notice-copy strong {
  display: block;
  margin-bottom: 0.2rem;
}

.beta-notice-copy p {
  margin: 0;
  color: var(--text-muted);
  line-height: 1.45;
}

.beta-notice-dismiss {
  flex: 0 0 auto;
  padding: 0.34rem 0.55rem;
  border: 1px solid var(--glass-border);
  border-radius: 0.45rem;
  color: var(--text);
  background: var(--bg-light);
  font-size: 0.75rem;
  cursor: pointer;
}

.collection-kicker {
  margin: 0 0 0.2rem;
  color: var(--primary);
  font-size: 0.73rem;
  font-weight: 700;
  letter-spacing: 0.1em;
  text-transform: uppercase;
}

.collection-summary {
  margin: 0.3rem 0 0;
  color: var(--text-muted);
  font-size: 0.84rem;
}

.care-link {
  display: inline-flex;
  align-items: center;
  align-self: center;
  gap: 0.5rem;
  padding: 0.45rem 0.6rem 0.45rem 0.75rem;
  border: 1px solid var(--glass-border);
  border-radius: 999px;
  color: var(--text-muted);
  background: var(--bg-light);
  font-size: 0.78rem;
  font-weight: 600;
  text-decoration: none;
  transition: border-color 0.18s ease, color 0.18s ease;
}

.care-link:hover {
  border-color: color-mix(in srgb, var(--primary) 50%, transparent);
  color: var(--text);
}

.care-link strong {
  display: grid;
  min-width: 1.4rem;
  height: 1.4rem;
  place-items: center;
  border-radius: 50%;
  color: var(--primary);
  background: var(--primary-soft);
  font-size: 0.7rem;
}

.card-ratings {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.5rem;
  margin-top: 0.35rem;
  font-size: 0.8rem;
  font-weight: 700;
  line-height: 1.2;
}

.card-ratings .community {
  margin-left: auto;
}

.filters {
  display: flex;
  gap: 0.75rem;
  flex-wrap: wrap;
  width: 100%;
  justify-content: flex-end;
}

.search-input, .filter-select {
  width: auto;
  min-width: 150px;
}

@media (max-width: 639px) {
  .list-header-top {
    flex-wrap: wrap;
  }

  .list-header-actions {
    flex-wrap: wrap;
    margin-left: auto;
  }

  .beta-transition-notice {
    flex-wrap: wrap;
  }

  .beta-notice-dismiss {
    margin-left: 2.07rem;
  }

  .filters {
    flex-direction: column;
    justify-content: stretch;
  }

  .search-input, .filter-select {
    width: 100%;
    min-width: unset;
  }
}

.game-card {
  background: var(--surface);
  border-radius: 0.75rem;
  overflow: hidden;
  border: 1px solid var(--glass-border);
  position: relative;
  transition: transform 0.2s cubic-bezier(0.4, 0, 0.2, 1), box-shadow 0.2s ease, border-color 0.2s ease, background-color 0.2s ease;
  box-shadow: var(--glass-shadow);
}

.game-card:hover {
  transform: translateY(-3px);
  background: var(--surface-raised);
  box-shadow: 0 12px 28px rgba(0, 0, 0, 0.35);
  border-color: var(--glass-border-hover);
}

.cover {
  aspect-ratio: 3/4;
  background: var(--surface-subtle);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 3.5rem;
  overflow: hidden;
  border-bottom: 1px solid var(--glass-border);
}

.cover-image {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}

.info {
  padding: 0.85rem 1rem 1rem;
}

.info h3 {
  font-size: 0.98rem;
  margin-bottom: 0.2rem;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.meta {
  display: flex;
  gap: 0.4rem;
  margin-top: 0.45rem;
  flex-wrap: wrap;
}

.badge {
  background: var(--surface-subtle);
  padding: 0.18rem 0.45rem;
  border-radius: 0.25rem;
  font-size: 0.72rem;
  color: var(--text-muted);
  border: 1px solid var(--glass-border);
}

.value {
  color: var(--success);
  font-weight: 700;
  font-family: var(--font-data);
  font-size: 0.95rem;
  margin-top: 0.5rem;
}

.card-link {
  position: absolute;
  inset: 0;
}

.type-badge {
  background: var(--primary-soft);
  color: var(--primary);
  border-color: color-mix(in srgb, var(--primary) 35%, transparent);
  font-weight: 600;
}

</style>
