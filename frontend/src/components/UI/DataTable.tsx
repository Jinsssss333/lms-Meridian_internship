import { useState, type ReactNode } from 'react'
import { ChevronUp, ChevronDown, ChevronsUpDown, ChevronLeft, ChevronRight, InboxIcon } from 'lucide-react'

export interface Column<T> {
  key:         string
  header:      string
  sortable?:   boolean
  width?:      number | string
  render:      (row: T) => ReactNode
  className?:  string
}

interface DataTableProps<T> {
  columns:     Column<T>[]
  data:        T[]
  loading?:    boolean
  emptyText?:  string
  page?:       number
  totalPages?: number
  onPageChange?: (page: number) => void
  total?:      number
  pageSize?:   number
  rowKey:      (row: T) => string
  onRowClick?: (row: T) => void
  rowClassName?: (row: T) => string
  selected?:   Set<string>
  onSelectRow?: (key: string, checked: boolean) => void
  onSelectAll?: (checked: boolean) => void
}

function SkeletonRow({ cols }: { cols: number }) {
  return (
    <tr>
      {Array.from({ length: cols }).map((_, i) => (
        <td key={i} style={{ padding: '14px 16px' }}>
          <div
            className="skeleton"
            style={{
              height: 14,
              width: i === 0 ? '80%' : i % 3 === 0 ? '50%' : '65%',
              borderRadius: 6,
            }}
          />
        </td>
      ))}
    </tr>
  )
}

export default function DataTable<T>({
  columns, data, loading, emptyText = 'No records found',
  page = 1, totalPages = 1, onPageChange, total, pageSize = 20,
  rowKey, onRowClick, rowClassName, selected, onSelectRow, onSelectAll,
}: DataTableProps<T>) {
  const [sortKey, setSortKey]       = useState<string | null>(null)
  const [sortOrder, setSortOrder]   = useState<'asc' | 'desc'>('asc')

  const handleSort = (key: string) => {
    if (sortKey === key) {
      setSortOrder(o => o === 'asc' ? 'desc' : 'asc')
    } else {
      setSortKey(key)
      setSortOrder('asc')
    }
  }

  const sortedData = [...data].sort((a, b) => {
    if (!sortKey) return 0
    const col = columns.find(c => c.key === sortKey)
    if (!col) return 0
    // We do client-side sort on the rendered text for simplicity
    const av = String((a as Record<string, unknown>)[sortKey] ?? '')
    const bv = String((b as Record<string, unknown>)[sortKey] ?? '')
    const cmp = av.localeCompare(bv, undefined, { numeric: true })
    return sortOrder === 'asc' ? cmp : -cmp
  })

  const allSelected = data.length > 0 && selected && data.every(r => selected.has(rowKey(r)))

  const hasCheckbox = !!onSelectRow

  return (
    <div>
      <div className="table-container">
        <table>
          <thead>
            <tr>
              {hasCheckbox && (
                <th style={{ width: 48, textAlign: 'center' }}>
                  <input
                    type="checkbox"
                    checked={allSelected}
                    onChange={e => onSelectAll?.(e.target.checked)}
                    style={{ cursor: 'pointer', accentColor: 'var(--accent-primary)' }}
                  />
                </th>
              )}
              {columns.map(col => (
                <th
                  key={col.key}
                  style={{ width: col.width }}
                  onClick={() => col.sortable && handleSort(col.key)}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                    {col.header}
                    {col.sortable && (
                      <span style={{ opacity: 0.6 }}>
                        {sortKey === col.key ? (
                          sortOrder === 'asc' ? <ChevronUp size={12} /> : <ChevronDown size={12} />
                        ) : (
                          <ChevronsUpDown size={12} />
                        )}
                      </span>
                    )}
                  </div>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {loading ? (
              Array.from({ length: 8 }).map((_, i) => (
                <SkeletonRow key={i} cols={columns.length + (hasCheckbox ? 1 : 0)} />
              ))
            ) : sortedData.length === 0 ? (
              <tr>
                <td
                  colSpan={columns.length + (hasCheckbox ? 1 : 0)}
                  style={{ textAlign: 'center', padding: '60px 16px' }}
                >
                  <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 12 }}>
                    <InboxIcon size={40} color="var(--text-disabled)" />
                    <div style={{ fontSize: 14, color: 'var(--text-muted)' }}>{emptyText}</div>
                  </div>
                </td>
              </tr>
            ) : (
              sortedData.map(row => {
                const key = rowKey(row)
                const isSelected = selected?.has(key)
                const customClass = rowClassName?.(row) ?? ''
                return (
                  <tr
                    key={key}
                    className={customClass}
                    onClick={() => onRowClick?.(row)}
                    style={{
                      cursor: onRowClick ? 'pointer' : 'default',
                      background: isSelected ? 'rgba(99,102,241,0.06)' : undefined,
                    }}
                  >
                    {hasCheckbox && (
                      <td style={{ textAlign: 'center' }} onClick={e => e.stopPropagation()}>
                        <input
                          type="checkbox"
                          checked={isSelected ?? false}
                          onChange={e => onSelectRow?.(key, e.target.checked)}
                          style={{ cursor: 'pointer', accentColor: 'var(--accent-primary)' }}
                        />
                      </td>
                    )}
                    {columns.map(col => (
                      <td key={col.key} className={col.className}>
                        {col.render(row)}
                      </td>
                    ))}
                  </tr>
                )
              })
            )}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      {totalPages > 1 && (
        <div style={{
          display: 'flex', alignItems: 'center', justifyContent: 'space-between',
          padding: '14px 16px',
          borderTop: '1px solid var(--border)',
        }}>
          <div style={{ fontSize: 13, color: 'var(--text-muted)' }}>
            {total !== undefined && (
              <span>
                Showing {Math.min((page - 1) * pageSize + 1, total)}–{Math.min(page * pageSize, total)} of {total.toLocaleString()}
              </span>
            )}
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
            <button
              className="btn btn-secondary btn-sm"
              onClick={() => onPageChange?.(page - 1)}
              disabled={page <= 1}
            >
              <ChevronLeft size={13} /> Prev
            </button>

            {Array.from({ length: Math.min(totalPages, 7) }, (_, i) => {
              let pageNum: number
              if (totalPages <= 7) {
                pageNum = i + 1
              } else if (page <= 4) {
                pageNum = i + 1
              } else if (page >= totalPages - 3) {
                pageNum = totalPages - 6 + i
              } else {
                pageNum = page - 3 + i
              }
              return (
                <button
                  key={pageNum}
                  className="btn btn-sm"
                  onClick={() => onPageChange?.(pageNum)}
                  style={{
                    background: pageNum === page ? 'var(--grad-primary)' : 'var(--bg-card)',
                    border: `1px solid ${pageNum === page ? 'transparent' : 'var(--border)'}`,
                    color: pageNum === page ? '#fff' : 'var(--text-secondary)',
                    minWidth: 32,
                    padding: '4px 8px',
                  }}
                >
                  {pageNum}
                </button>
              )
            })}

            <button
              className="btn btn-secondary btn-sm"
              onClick={() => onPageChange?.(page + 1)}
              disabled={page >= totalPages}
            >
              Next <ChevronRight size={13} />
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
