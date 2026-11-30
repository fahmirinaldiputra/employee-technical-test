import { ChangeEvent, FormEvent, useRef, useState } from 'react'
import './App.css'

interface AnalyzeResult {
  project: string | null
  completed: string[]
  in_progress: string[]
  pending: string[]
  blockers: string[]
}

const SAMPLE_REPORT = `Project: CIT-30
Pada hari ini teknisi telah menyelesaikan instalasi access point di lokasi pelanggan. Konfigurasi VLAN masih dalam proses pengerjaan. Pengujian koneksi jaringan belum dilakukan karena akses ke switch utama belum diberikan oleh tim terkait. Dokumentasi pekerjaan juga belum dibuat.`

const CATEGORIES: Array<{
  key: keyof Omit<AnalyzeResult, 'project'>
  title: string
  className: string
}> = [
  { key: 'completed', title: 'Completed', className: 'category-completed' },
  { key: 'in_progress', title: 'In Progress', className: 'category-in-progress' },
  { key: 'pending', title: 'Pending', className: 'category-pending' },
  { key: 'blockers', title: 'Blockers', className: 'category-blockers' },
]

export default function App() {
  const [reportText, setReportText] = useState('')
  const [pdfFile, setPdfFile] = useState<File | null>(null)
  const [result, setResult] = useState<AnalyzeResult | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const fileInputRef = useRef<HTMLInputElement | null>(null)

  function clearFileInput() {
    setPdfFile(null)
    if (fileInputRef.current) {
      fileInputRef.current.value = ''
    }
  }

  function handleFileChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0] ?? null
    if (!file) {
      setPdfFile(null)
      return
    }
    if (!file.name.toLowerCase().endsWith('.pdf') && file.type !== 'application/pdf') {
      setError('Hanya file PDF (.pdf) yang diperbolehkan.')
      clearFileInput()
      return
    }
    setPdfFile(file)
    setError(null)
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()

    const trimmed = reportText.trim()
    if (!pdfFile && !trimmed) {
      setError('Masukkan teks laporan atau pilih file PDF terlebih dahulu.')
      return
    }

    setLoading(true)
    setError(null)

    try {
      let response: Response

      if (pdfFile) {
        const formData = new FormData()
        formData.append('file', pdfFile)
        response = await fetch('/api/analyze-pdf', {
          method: 'POST',
          body: formData,
        })
      } else {
        response = await fetch('/api/analyze', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({ report_text: trimmed }),
        })
      }

      const data = await response.json().catch(() => null)

      if (!response.ok) {
        const message =
          data && typeof data.detail === 'string'
            ? data.detail
            : `Gagal menganalisis laporan (HTTP ${response.status}).`
        throw new Error(message)
      }

      setResult(data as AnalyzeResult)
    } catch (err) {
      const message =
        err instanceof Error
          ? err.message
          : 'Terjadi kesalahan saat menghubungi server.'
      setError(message)
    } finally {
      setLoading(false)
    }
  }

  function handleLoadSample() {
    clearFileInput()
    setReportText(SAMPLE_REPORT)
    setError(null)
  }

  function handleClear() {
    setReportText('')
    clearFileInput()
    setResult(null)
    setError(null)
  }

  return (
    <main className="container">
      <header className="header">
        <h1>AI-Powered Work Report Analyzer</h1>
        <p>
          Masukkan laporan pekerjaan teknisi atau upload file PDF untuk
          mengekstrak status pekerjaan dan kendala secara terstruktur.
        </p>
      </header>

      <section className="card">
        <form onSubmit={handleSubmit}>
          <label htmlFor="report-input" className="form-label">
            Technician Work Report
          </label>
          <textarea
            id="report-input"
            className="textarea"
            value={reportText}
            onChange={(e) => {
              setReportText(e.target.value)
              if (pdfFile) clearFileInput()
            }}
            placeholder="Tempel laporan pekerjaan teknisi di sini..."
            disabled={loading}
          />

          <div className="upload-row">
            <label htmlFor="pdf-upload" className="upload-label">
              Atau upload PDF (.pdf):
            </label>
            <input
              ref={fileInputRef}
              id="pdf-upload"
              type="file"
              accept=".pdf,application/pdf"
              className="file-input"
              onChange={handleFileChange}
              disabled={loading}
            />
            {pdfFile && (
              <span className="file-pill">
                {pdfFile.name}
                <button
                  type="button"
                  className="file-remove"
                  onClick={clearFileInput}
                  aria-label="Hapus file PDF"
                  disabled={loading}
                >
                  ×
                </button>
              </span>
            )}
          </div>

          <div className="actions">
            <button
              type="submit"
              className="btn btn-primary"
              disabled={loading}
            >
              {loading && <span className="spinner" aria-hidden="true" />}
              {loading
                ? 'Analyzing...'
                : pdfFile
                  ? 'Analyze PDF'
                  : 'Analyze'}
            </button>

            <button
              type="button"
              className="btn btn-secondary"
              onClick={handleLoadSample}
              disabled={loading}
            >
              Load Sample
            </button>

            <button
              type="button"
              className="btn btn-secondary"
              onClick={handleClear}
              disabled={loading || (!reportText && !pdfFile && !result && !error)}
            >
              Clear
            </button>
          </div>
        </form>

        {loading && (
          <div className="alert alert-loading" role="status">
            Sedang menganalisis laporan dengan AI...
          </div>
        )}

        {error && (
          <div className="alert alert-error" role="alert">
            {error}
          </div>
        )}
      </section>

      {result && (
        <section className="results-section" aria-label="Hasil Analisis">
          <div className="project-banner">
            <span className="project-label">Project</span>
            <span className="project-name">
              {result.project || 'Tidak disebutkan'}
            </span>
          </div>

          <div className="grid">
            {CATEGORIES.map(({ key, title, className }) => {
              const items = result[key]
              return (
                <article key={key} className={`category-card ${className}`}>
                  <div className="category-header">
                    <h2 className="category-title">{title}</h2>
                    <span className="badge">{items.length}</span>
                  </div>
                  {items.length > 0 ? (
                    <ul className="item-list">
                      {items.map((item, idx) => (
                        <li key={`${key}-${idx}`}>{item}</li>
                      ))}
                    </ul>
                  ) : (
                    <p className="empty-text">Tidak ada item.</p>
                  )}
                </article>
              )
            })}
          </div>
        </section>
      )}
    </main>
  )
}
