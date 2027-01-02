<template>
  <div class="report-page">
    <div class="report-actions no-print">
      <router-link to="/more" class="back-link">← More</router-link>
      <div class="flex gap-2">
        <button type="button" class="btn btn-primary" :disabled="!report" @click="printReport">Print / Save PDF</button>
        <a class="btn btn-secondary" href="/api/report/collection.csv" download>Download CSV</a>
      </div>
    </div>

    <div v-if="loading" class="loading">Building report...</div>
    <p v-else-if="error" class="text-error">{{ error }}</p>

    <article v-else-if="report" class="report-sheet">
      <header class="report-header">
        <div>
          <h1>Collection Report</h1>
          <p class="report-date">Generated {{ formatDate(report.generated_at) }}</p>
        </div>
        <div class="report-summary">
          <div><strong>{{ report.summary.distinct_items }}</strong><span>entries</span></div>
          <div><strong>{{ report.summary.total_quantity }}</strong><span>physical items</span></div>
          <div v-if="report.summary.estimated_total_value != null">
            <strong>{{ formatMoney(report.summary.estimated_total_value) }}</strong>
            <span>estimated value</span>
          </div>
        </div>
      </header>

      <p class="report-note">
        {{ report.value_note }} Private notes, play notes, storage locations, purchase details and wishlist entries are excluded.
      </p>

      <div class="report-table-wrap">
      <table class="report-table">
        <thead>
          <tr>
            <th class="col-image">Image</th>
            <th>Title</th>
            <th>Platform</th>
            <th>Type</th>
            <th>Region</th>
            <th>Condition</th>
            <th>Completeness</th>
            <th class="col-number">Qty</th>
            <th class="col-number">Est. value</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(item, index) in report.items" :key="index">
            <td class="col-image">
              <img v-if="item.image" :src="item.image" :alt="item.title" class="report-cover" />
              <span v-else class="no-cover">—</span>
            </td>
            <td class="col-title">{{ item.title }}</td>
            <td>{{ item.platform || '—' }}</td>
            <td>{{ item.type || '—' }}</td>
            <td>{{ item.region || '—' }}</td>
            <td>{{ item.condition || '—' }}</td>
            <td>{{ item.completeness || '—' }}</td>
            <td class="col-number">{{ item.quantity }}</td>
            <td class="col-number">{{ item.estimated_value != null ? formatMoney(item.estimated_value) : '—' }}</td>
          </tr>
          <tr v-if="report.items.length === 0">
            <td colspan="9" class="empty-row">No owned items in the collection.</td>
          </tr>
        </tbody>
      </table>
      </div>
    </article>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { reportApi } from '../api'

const report = ref(null)
const loading = ref(true)
const error = ref('')

function formatDate(value) {
  if (!value) return ''
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString()
}

function formatMoney(value) {
  const amount = Number(value)
  if (!Number.isFinite(amount)) return '—'
  return new Intl.NumberFormat('en-US', { style: 'currency', currency: 'EUR' }).format(amount)
}

function printReport() {
  window.print()
}

onMounted(async () => {
  try {
    const res = await reportApi.collection()
    if (res.ok) report.value = res.data
    else error.value = 'Could not build the collection report.'
  } catch (e) {
    console.error('Report failed:', e)
    error.value = 'Could not build the collection report.'
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.report-page {
  max-width: 1180px;
  margin: 0 auto;
  padding: 1rem;
}

.report-actions {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.75rem;
  flex-wrap: wrap;
  margin-bottom: 1rem;
}

.report-sheet {
  background: var(--card, #fff);
  color: var(--text, #111);
  border: 1px solid var(--border, #ddd);
  border-radius: 0.75rem;
  padding: 1.25rem;
}

.report-header {
  display: flex;
  justify-content: space-between;
  gap: 1rem;
  flex-wrap: wrap;
  align-items: flex-start;
  margin-bottom: 0.75rem;
}

.report-header h1 {
  margin: 0 0 0.25rem;
  font-size: 1.5rem;
}

.report-date {
  margin: 0;
  color: var(--text-muted, #555);
  font-size: 0.85rem;
}

.report-summary {
  display: flex;
  gap: 1.25rem;
  flex-wrap: wrap;
}

.report-summary div {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
}

.report-summary strong {
  font-size: 1.1rem;
}

.report-summary span {
  font-size: 0.75rem;
  color: var(--text-muted, #555);
}

.report-note {
  font-size: 0.8rem;
  color: var(--text-muted, #555);
  border-left: 3px solid var(--primary, #888);
  padding-left: 0.6rem;
  margin: 0.75rem 0 1rem;
}

.report-table-wrap {
  width: 100%;
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
}

.report-table {
  width: 100%;
  min-width: 760px;
  border-collapse: collapse;
  font-size: 0.82rem;
}

.report-table th,
.report-table td {
  border-bottom: 1px solid rgba(127, 127, 127, 0.25);
  padding: 0.4rem 0.45rem;
  text-align: left;
  vertical-align: middle;
}

.report-table th {
  font-size: 0.72rem;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--text-muted, #555);
}

.report-cover {
  width: 38px;
  height: 50px;
  object-fit: cover;
  border-radius: 0.25rem;
  display: block;
}

.no-cover {
  color: var(--text-muted, #777);
}

.col-title {
  font-weight: 600;
}

.col-number {
  text-align: right;
  white-space: nowrap;
}

.empty-row {
  text-align: center;
  color: var(--text-muted, #555);
  padding: 1.5rem;
}

@media print {
  .report-page {
    max-width: none;
    padding: 0;
  }

  .no-print {
    display: none !important;
  }

  .report-sheet {
    border: none;
    border-radius: 0;
    padding: 0;
    background: #fff;
    color: #111;
  }

  .report-table-wrap {
    overflow: visible;
  }

  .report-table {
    min-width: 0;
    font-size: 9pt;
  }

  .report-table th,
  .report-table td {
    border-bottom: 1px solid #bbb;
  }

  :global(.desktop-sidebar),
  :global(.desktop-quit),
  :global(.mobile-header),
  :global(.mobile-nav) {
    display: none !important;
  }

  :global(.main-content) {
    margin: 0 !important;
    padding: 0 !important;
  }
}
</style>
