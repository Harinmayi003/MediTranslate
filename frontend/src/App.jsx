
import { useRef, useState } from 'react'
import './App.css'
import ReactMarkdown from "react-markdown";
import Auth from './Auth'
const API = 'http://localhost:8000'

const languages = [
  'English',
  'Hindi',
  'Telugu',
  'Kannada',
  'Tamil',
  'Malayalam',
]

function Brand() {
  return (
    <a className="brand" href="#home">
      <span className="brand-symbol">m<span>✳</span></span>
      <span>
        medi<strong>translate</strong>
        <small>HEALTH, UNDERSTOOD.</small>
      </span>
    </a>
  )
}

function Illustration() {
  return (
    <div className="artboard">
      <div className="art-halo" />
      <span className="art-star star-a">✳</span>
      <span className="art-star star-b">✦</span>

      <div className="mini-note">
        <span>✧</span>
        <div>
          <small>MADE FOR CLARITY</small>
          <b>Care, in every detail.</b>
        </div>
      </div>

      <div className="paper">
        <div className="paper-top">
          <i /> YOUR HEALTH REPORT <span>•••</span>
        </div>

        <h3>A clearer picture<br /><em>starts here.</em></h3>

        <div className="fake-line w90" />
        <div className="fake-line w60" />

        <div className="paper-result">
          <div>
            <small>HAEMOGLOBIN</small>
            <b>12.8 <i>g/dL</i></b>
          </div>
          <label>● In range</label>
        </div>

        <div className="paper-result">
          <div>
            <small>WHITE BLOOD CELLS</small>
            <b>7,200 <i>cells/µL</i></b>
          </div>
          <label>● In range</label>
        </div>

        <div className="paper-caption">
          ✳ Your results, made understandable.
        </div>
      </div>

      <div className="translation-card">
        <span className="translate-mark"></span>
        <div>
          <small>TRANSLATE IN YOUR LANGUAGE</small>
          <b>आपकी रिपोर्ट, अब सरल भाषा में।</b>
          
        </div>
        <i>✓</i>
      </div>
    </div>
  )
}

function App() {
  const input = useRef(null)
  const prescriptionInput = useRef(null)

  // Medical report states
  const [file, setFile] = useState(null)
  const [language, setLanguage] = useState('Hindi')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState(null)
  const [isAuthenticated, setIsAuthenticated] = useState(
  Boolean(localStorage.getItem('access_token'))
)
    // My Reports states
  const [savedReports, setSavedReports] = useState([])
  const [reportsLoading, setReportsLoading] = useState(false)
  const [reportsError, setReportsError] = useState('')
  const [selectedReport, setSelectedReport] = useState(null)
  const [activeView, setActiveView] = useState('home')

  // Prescription reader states
  const [prescriptionFile, setPrescriptionFile] = useState(null)
  const [prescriptionBusy, setPrescriptionBusy] = useState(false)
  const [prescriptionError, setPrescriptionError] = useState('')
  const [prescriptionResult, setPrescriptionResult] = useState(null)

  // Original prescription image preview
  const [previewImage, setPreviewImage] = useState(false)

  // Medical report file selection
  function chooseFile(f) {
    if (!f) return

    if (!/\.(pdf|png|jpe?g)$/i.test(f.name)) {
      setError('Please choose a PDF, JPG or PNG file.')
      return
    }

    if (f.size > 10 * 1024 * 1024) {
      setError('The file must be smaller than 10 MB.')
      return
    }

    setFile(f)
    setError('')
    setResult(null)
  }

  // Process medical report
  async function submit(e) {
    e.preventDefault()

    if (!file) {
      setError('Please choose a report first.')
      return
    }

    setBusy(true)
    setError('')
    setResult(null)

    const form = new FormData()
    form.append('file', file)
    form.append('target_language', language)

    
    try {
      const token = localStorage.getItem('access_token')

      const response = await fetch(`${API}/process-report`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
       },
       body: form,
   })

  


      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.detail || 'Report processing failed.')
      }

      setResult(data)

      setTimeout(() => {
        document.getElementById('results')?.scrollIntoView({
          behavior: 'smooth',
        })
      }, 100)

    } catch (err) {
      setError(
        `${err.message} Make sure the AI service is running at localhost:8000.`
      )
    } finally {
      setBusy(false)
    }
  }

  // Reset medical report
  function reset() {
    setFile(null)
    setResult(null)
    setError('')

    if (input.current) {
      input.current.value = ''
    }
  }

  // Prescription file selection
  function choosePrescriptionFile(f) {
    if (!f) return

    const allowedExtensions = /\.(png|jpe?g|webp)$/i

    if (!allowedExtensions.test(f.name)) {
      setPrescriptionError('Please upload a JPG, PNG or WEBP image.')
      return
    }

    if (f.size > 10 * 1024 * 1024) {
      setPrescriptionError('File size must be less than 10 MB.')
      return
    }

    setPrescriptionFile(f)
    setPrescriptionError('')
    setPrescriptionResult(null)
  }

  // Extract handwritten prescription
  async function submitPrescription(e) {
    e.preventDefault()

    if (!prescriptionFile) {
      setPrescriptionError('Please upload a prescription image first.')
      return
    }

    setPrescriptionBusy(true)
    setPrescriptionError('')
    setPrescriptionResult(null)

    try {
      const formData = new FormData()
      formData.append('file', prescriptionFile)

      const response = await fetch(`${API}/extract-prescription`, {
        method: 'POST',
        body: formData,
      })

      const data = await response.json()

      if (!response.ok) {
        throw new Error(
          data.detail || 'Could not process the prescription.'
        )
      }

      setPrescriptionResult(data)

      setTimeout(() => {
        document.getElementById('prescription-results')?.scrollIntoView({
          behavior: 'smooth',
          block: 'start',
        })
      }, 100)

    } catch (err) {
      setPrescriptionError(
        `${err.message} Make sure the AI service is running.`
      )
    } finally {
      setPrescriptionBusy(false)
    }
  }

  // Reset prescription reader
  function resetPrescription() {
    setPrescriptionFile(null)
    setPrescriptionError('')
    setPrescriptionResult(null)
    setPreviewImage(false)

    if (prescriptionInput.current) {
      prescriptionInput.current.value = ''
    }
  }

  // Safely display prescription fields
  function prescriptionValue(value) {
    if (
      value === null ||
      value === undefined ||
      value === '' ||
      value === 'null'
    ) {
      return 'Not specified in prescription'
    }

    return String(value)
  }
  

  // Fetch saved medical reports
  async function fetchReports() {
  const token = localStorage.getItem('access_token')

  if (!token) {
    setReportsError('Please log in to view your reports.')
    return
  }

  setReportsLoading(true)
  setReportsError('')

  try {
    const response = await fetch(`${API}/reports`, {
      headers: {
        Authorization: `Bearer ${token}`,
      },
    })

    const data = await response.json()

    if (!response.ok) {
      throw new Error(data.detail || 'Unable to load reports.')
    }

    setSavedReports(data)
  } catch (err) {
    setReportsError(err.message)
  } finally {
    setReportsLoading(false)
  }
}

  // Open a saved report and retrieve its complete stored results
  async function openSavedReport(reportId) {
    setReportsError('')

    try {
      const token = localStorage.getItem('access_token')

      const response = await fetch(`${API}/reports/${reportId}`, {
        headers: {
          Authorization: `Bearer ${token}`,
  },
})
      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.detail || 'Could not open this report.')
      }

      setSelectedReport(data)
      setActiveView('report')
      window.scrollTo({ top: 0, behavior: 'smooth' })
    } catch (err) {
      setReportsError(err.message)
    }
  }

  // Delete a saved report
  async function deleteSavedReport(reportId) {
    const confirmed = window.confirm(
      'Delete this saved report? This action cannot be undone.'
    )

    if (!confirmed) return

    try {
  const token = localStorage.getItem('access_token')

  const response = await fetch(`${API}/reports/${reportId}`, {
    method: 'DELETE',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })

  const data = await response.json().catch(() => ({}))

      if (!response.ok) {
        throw new Error(data.detail || 'Could not delete this report.')
      }

      setSavedReports(current =>
        current.filter(report => report.id !== reportId)
      )

      if (selectedReport?.id === reportId) {
        setSelectedReport(null)
        setActiveView('reports')
      }
    } catch (err) {
      setReportsError(err.message)
    }
  }

  function returnToHome() {
    setActiveView('home')
    setSelectedReport(null)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  function formatReportDate(value) {
    if (!value) return 'Date unavailable'

    const date = new Date(value)
    if (Number.isNaN(date.getTime())) return String(value)

    return date.toLocaleString(undefined, {
      day: 'numeric',
      month: 'short',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    })
  }

  function reportDataValue(report) {
    return report?.report_data || report?.data || {}
  }

  function reportListTitle(report) {
    return report.original_filename || report.filename || 'Medical report'
  }

  function handleLogout() {
  localStorage.removeItem('access_token')
  localStorage.removeItem('user_email')
  setIsAuthenticated(false)
  setSavedReports([])
  setSelectedReport(null)
  setResult(null)
}

if (!isAuthenticated) {
  return <Auth onLogin={() => setIsAuthenticated(true)} />
}

  return (
    <div className="app-shell">

      {/* NAVIGATION */}
      <header className="navbar">
        <div className="nav-inner">
          <Brand />

          <nav>  
             <a href="#how">The process</a>  
             <a href="#approach">Our approach</a>   
             <a href="#languages">Languages</a>   
             <a href="#prescription">Prescription reader</a>

           <a
            href="#my-reports"
            onClick={(e) => {
              e.preventDefault()
              setActiveView('reports')
              fetchReports()
              setTimeout(() => {
                document.getElementById('my-reports')?.scrollIntoView({
                  behavior: 'smooth',
                  block: 'start',
               })
            }, 100)
         }}


>       My Reports   
       </a>

       <button
         type="button"
         className="nav-button"
         onClick={handleLogout}
        >
          Log out
        </button>
      </nav>

          <a className="nav-button" href="#upload">
            Try it now <span>↗</span>
          </a>
        </div>
      </header>

      <main>

        {/* HERO */}
        <section className="hero" id="home">
          <div className="hero-copy">
            <div className="eyebrow">
              <span>✳</span> A LITTLE MORE CLARITY, A LOT MORE YOU
            </div>

            <h1>
              Your health report,<br />
              without the <em>guesswork.</em>
            </h1>

            <p className="hero-sub">
              Medical language can feel like another world. We turn the
              details in your report into clear, simple explanations —
              in a language that feels like yours.
            </p>

            <div className="hero-actions">
              <a className="primary-button" href="#upload">
                Understand your report <span>↗</span>
              </a>

              <a className="quiet-link" href="#how">
                Discover how <span>↓</span>
              </a>
            </div>

            <div className="hero-proof">
              <div className="proof-dots">
                <i>✳</i>
                <i>అ</i>
                <i>♥</i>
              </div>

              <span>
                Thoughtful technology.<br />
                <b>Human-first explanations.</b>
              </span>
            </div>
          </div>

          <Illustration />

          <div className="hero-baseline">
            <span>UNDERSTANDING IS A FORM OF CARE.</span>
            <span>01 — 03</span>
          </div>
        </section>

        {/* VALUES */}
        <section className="values" id="approach">
          <div>
            <span className="value-icon">♡</span>
            <span>
              <b>Carefully considered</b>
              <small>Designed with safety in mind</small>
            </span>
          </div>

          <div>
            <span className="value-icon lilac">அ</span>
            <span>
              <b>Made for many languages</b>
              <small>Clarity beyond translation</small>
            </span>
          </div>

          <div>
            <span className="value-icon butter">✧</span>
            <span>
              <b>Simple by design</b>
              <small>Less jargon, more understanding</small>
            </span>
          </div>
        </section>

        {/* PROCESS */}
        <section className="process-section" id="how">
          <div className="eyebrow">
            A BETTER WAY TO READ YOUR REPORT
          </div>

          <div className="section-intro">
            <h2>
              Three small steps.<br />
              <em>A clearer picture.</em>
            </h2>

            <p>
              No medical dictionary required. Just your report,
              your language, and a little more context.
            </p>
          </div>

          <div className="steps">
            <article className="step sage">
              <small>01 / UPLOAD</small>
              <div className="step-visual">
                <span className="document-icon">▤</span>
                <i>✳</i>
              </div>
              <h3>Bring your report</h3>
              <p>
                Upload a PDF or a clear photo of your medical report.
                We’ll read the details for you.
              </p>
            </article>

            <article className="step lilac">
              <small>02 / UNDERSTAND</small>
              <div className="step-visual">
                <span className="text-icon">Aa</span>
                <i>✦</i>
              </div>
              <h3>Make sense of it</h3>
              <p>
                See extracted results alongside the reference ranges
                printed on your report.
              </p>
            </article>

            <article className="step yellow">
              <small>03 / TRANSLATE</small>
              <div className="step-visual language-art">
                <span>अ</span>
                <span>అ</span>
                <span>அ</span>
              </div>
              <h3>Read it your way</h3>
              <p>
                Explore plain-language explanations in a language
                that feels comfortable.
              </p>
            </article>
          </div>
        </section>

        {/* MEDICAL REPORT UPLOAD */}
        <section className="upload-section" id="upload">
          <div className="upload-copy">
            <div className="eyebrow">
              YOUR REPORT, A LITTLE LESS INTIMIDATING
            </div>

            <h2>
              Let’s make sense<br />
              of <em>what’s on the page.</em>
            </h2>

            <p>
              Start with a report you already have. We’ll extract
              the visible information and explain it in simple language.
            </p>

            <div className="privacy-note">
              <span>♧</span>
              <div>
                <b>A note on your privacy</b>
                <small>
                  Use sample or de-identified reports while testing.
                  Avoid uploading sensitive personal information.
                </small>
              </div>
            </div>
          </div>

          <form className="upload-card" onSubmit={submit}>
            <div className="card-heading">
              <div>
                <small>STEP 01</small>
                <h3>Upload your report</h3>
              </div>
              <span>PDF · JPG · PNG</span>
            </div>

            <div
              className={`dropzone ${file ? 'selected' : ''}`}
              onClick={() => input.current?.click()}
              onDragOver={e => e.preventDefault()}
              onDrop={e => {
                e.preventDefault()
                chooseFile(e.dataTransfer.files?.[0])
              }}
            >
              <input
                ref={input}
                type="file"
                accept=".pdf,.png,.jpg,.jpeg"
                hidden
                onChange={e => chooseFile(e.target.files?.[0])}
              />

              <span className="upload-icon">
                {file ? '✓' : '↑'}
              </span>

              <b>
                {file ? file.name : 'Drop your report right here'}
              </b>

              <small>
                {file
                  ? `${(file.size / 1048576).toFixed(2)} MB · Ready to process`
                  : <>or <u>browse files</u> from your device</>
                }
              </small>

              {file ? (
                <button
                  type="button"
                  className="remove"
                  onClick={e => {
                    e.stopPropagation()
                    reset()
                  }}
                >
                  Remove file ×
                </button>
              ) : (
                <label>Maximum file size: 10 MB</label>
              )}
            </div>

            <label className="field-title" htmlFor="language">
              STEP 02 <b>Choose your language</b>
            </label>

            <div className="select-box">
              <span>◎</span>

              <select
                id="language"
                value={language}
                onChange={e => setLanguage(e.target.value)}
              >
                {languages.map(l => (
                  <option key={l}>{l}</option>
                ))}
              </select>

              <span>⌄</span>
            </div>

            {error && (
              <div className="error" role="alert">
                {error}
              </div>
            )}

            <button className="submit-button" disabled={busy}>
              {busy
                ? <><i className="loader" /> Reading your report…</>
                : <>Make my report clearer <span>↗</span></>
              }
            </button>

            <p className="form-note">
              Informational support only — MediTranslate does not
              provide a diagnosis.
            </p>
          </form>
        </section>

        {/* MEDICAL REPORT RESULTS */}
        {result && (
          <section className="results" id="results">
            <div className="results-title">
              <div>
                <div className="eyebrow">YOUR REPORT, DECODED</div>

                <h2>
                  A clearer look at <em>your results.</em>
                </h2>

                <p>
                  {result.filename} · {result.pages || 1} page(s) ·
                  {' '}{result.target_language}
                </p>
              </div>

              <button onClick={reset}>
                Process another ↗
              </button>
            </div>

            {result.warning && (
              <div className="warning">
                ♧ <span>{result.warning}</span>
              </div>
            )}

            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>TEST</th>
                    <th>YOUR RESULT</th>
                    <th>REFERENCE RANGE</th>
                    <th>COMPARISON</th>
                  </tr>
                </thead>

                <tbody>
                  {(result.medical_data || []).map((x, i) => (
                    <tr key={i}>
                      <td>{x.test_name}</td>

                      <td>
                        <b>{x.result}</b> <small>{x.unit}</small>
                      </td>

                      <td>{x.reference_range}</td>

                      <td>
                        <span
                          className={`status ${
                            x.status === 'Within Reference Range'
                              ? 'in'
                              : 'out'
                          }`}
                        >
                          {x.status}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="explanations">
  <article className="explanation-card">
    <small>01 / SIMPLE ENGLISH</small>

    <h3>Your report, explained.</h3>

    <div className="explanation-content">
      <ReactMarkdown>
        {result.explanation || ""}
      </ReactMarkdown>
    </div>
  </article>

  <article className="explanation-card translated">
    <small>
      02 / {result.target_language.toUpperCase()}
    </small>

    <h3>In your language.</h3>

    <div className="explanation-content">
      <ReactMarkdown>
        {result.translated_explanation || ""}
      </ReactMarkdown>
    </div>
  </article>
</div>

<details className="extracted-report">
  <summary>
    View text extracted from the original report
  </summary>

  <pre>{result.extracted_text}</pre>
</details>
</section>
)}

        {/* PRESCRIPTION READER */}
        <section className="prescription-section" id="prescription">
          <div className="prescription-intro">
            <div className="eyebrow">
              HANDWRITTEN PRESCRIPTIONS, MADE CLEARER
            </div>

            <h2>
              A little clarity<br />
              for <em>every prescription.</em>
            </h2>

            <p>
              Upload a photograph of your doctor's handwritten
              prescription. Our AI will attempt to identify the
              medicine names and instructions written on it.
            </p>

            <div className="privacy-note">
              <span>✳</span>
              <div>
                <b>Accuracy comes first</b>
                <small>
                  Handwriting can be difficult to read. Always verify
                  extracted medicine information with your doctor
                  or pharmacist before use.
                </small>
              </div>
            </div>
          </div>

          <form
            className="prescription-card"
            onSubmit={submitPrescription}
          >
            <div className="card-heading">
              <div>
                <small>STEP 01</small>
                <h3>Upload prescription</h3>
              </div>

              <span>JPG · PNG · WEBP</span>
            </div>

            <div
              className={`dropzone ${
                prescriptionFile ? 'selected' : ''
              }`}
              onClick={() => prescriptionInput.current?.click()}
            >
              <input
                ref={prescriptionInput}
                type="file"
                accept="image/jpeg,image/png,image/webp"
                capture="environment"
                hidden
                onChange={e =>
                  choosePrescriptionFile(e.target.files?.[0])
                }
              />

              <span className="upload-icon">
                {prescriptionFile ? '✓' : '↑'}
              </span>

              <b>
                {prescriptionFile
                  ? prescriptionFile.name
                  : 'Upload your prescription image'}
              </b>

              <small>
                {prescriptionFile
                  ? `${(prescriptionFile.size / 1048576).toFixed(2)} MB · Ready to scan`
                  : <>Take a photo or <u>choose from gallery</u></>
                }
              </small>

              <label>
                Clear, well-lit images work best · Maximum 10 MB
              </label>

              {prescriptionFile && (
                <button
                  type="button"
                  className="remove"
                  onClick={e => {
                    e.stopPropagation()
                    resetPrescription()
                  }}
                >
                  Remove image ×
                </button>
              )}
            </div>

            {prescriptionFile && (
              <div className="prescription-preview">
                <img
                  src={URL.createObjectURL(prescriptionFile)}
                  alt="Prescription preview"
                  onClick={() => setPreviewImage(true)}
                />

                <button
                  type="button"
                  onClick={() => setPreviewImage(true)}
                >
                  View original image ↗
                </button>
              </div>
            )}

            {prescriptionError && (
              <div className="error" role="alert">
                {prescriptionError}
              </div>
            )}

            <button
              className="submit-button"
              disabled={prescriptionBusy}
            >
              {prescriptionBusy
                ? <><i className="loader" /> Reading handwriting…</>
                : <>Extract medicine details <span>↗</span></>
              }
            </button>

            <p className="form-note">
              AI-assisted extraction only. This feature does not
              prescribe medicines or determine how they should be taken.
            </p>
          </form>
        </section>

        {/* PRESCRIPTION RESULTS */}
        {prescriptionResult && (
          <section
            className="prescription-results"
            id="prescription-results"
          >
            <div className="results-title">
              <div>
                <div className="eyebrow">
                  YOUR PRESCRIPTION, READ
                </div>

                <h2>
                  Medicine details, <em>made clearer.</em>
                </h2>

                <p>
                  {prescriptionResult.filename}
                </p>
              </div>

              <button onClick={resetPrescription}>
                Scan another ↗
              </button>
            </div>

            <div className="warning">
              ♧ <span>
                AI extraction may contain mistakes. These details
                are not confirmed medical instructions. Verify
                every medicine and instruction with your doctor
                or pharmacist before use.
              </span>
            </div>

            {prescriptionResult.warning && (
              <div className="warning">
                ✳ <span>{prescriptionResult.warning}</span>
              </div>
            )}

            <div className="medicine-list">   {(prescriptionResult.medicines || []).length > 0 ? (     prescriptionResult.medicines.map((medicine, index) => (       <article className="medicine-card" key={index}>         <div className="medicine-heading">           <span className="medicine-number">             {String(index + 1).padStart(2, '0')}           </span>


      <div>
        <small>MEDICINE {index + 1}</small>
        <h3>
          {prescriptionValue(
            medicine.medicine_name ?? medicine.name
          )}
        </h3>
      </div>
    </div>

    <div className="medicine-details">
      <div>
        <small>DOSAGE</small>
        <p>{prescriptionValue(medicine.dosage)}</p>
      </div>

      <div>
        <small>FREQUENCY</small>
        <p>{prescriptionValue(medicine.frequency)}</p>
      </div>

      <div>
        <small>TIME OF DAY</small>
        <p>
          {prescriptionValue(
            medicine.timing ?? medicine.time
          )}
        </p>
      </div>

      <div>
        <small>FOOD INSTRUCTION</small>
        <p>{prescriptionValue(medicine.food_instruction)}</p>
      </div>

      <div>
        <small>DURATION</small>
        <p>{prescriptionValue(medicine.duration)}</p>
      </div>

      <div>
        <small>AI CONFIDENCE</small>
        <p>{prescriptionValue(medicine.confidence)}</p>
      </div>
    </div>
  </article>
))


) : (
<div className="warning">
No medicine details could be extracted reliably.
Please consult your prescribing doctor.
</div>
)}

</div>

{prescriptionResult.medicines?.length > 0 && (
  <div className="medicine-verification">
    <span>⚠</span>
    AI-extracted medicine names and instructions may contain errors.
    Verify every detail with your prescribing doctor or pharmacist
    before using any medicine.
  </div>
)}

            <div className="prescription-disclaimer">
              <b>Important safety reminder</b>
              <p>
                This is an AI-assisted reading of handwritten text,
                not a verified prescription. Do not start, stop,
                change or take medicines based only on these results.
                Confirm the original prescription with your doctor
                or pharmacist.
              </p>
            </div>
          </section>
        )}

        {/* LANGUAGES */}
        <section className="language-section" id="languages">
          <div>
            <div className="eyebrow">
              LANGUAGE SHOULD NEVER BE A BARRIER
            </div>

            <h2>
              Understanding sounds<br />
              <em>better in your language.</em>
            </h2>
          </div>

          <div className="language-pills">
            {[
              'English',
              'हिन्दी',
              'తెలుగు',
              'ಕನ್ನಡ',
              'தமிழ்',
              'മലയാളം',
            ].map(x => (
              <span key={x}>{x}</span>
            ))}
          </div>
        </section>

        {/* MY REPORTS */}
        {activeView !== 'home' && (
          <section className="my-reports-section" id="my-reports">
            <div className="my-reports-heading">
              <div>
                <div className="eyebrow">YOUR PERSONAL REPORT LIBRARY</div>
                <h2>
                  {activeView === 'report'
                    ? 'A closer look at your report.'
                    : <>Your reports, <em>all in one place.</em></>}
                </h2>
                <p>
                  Revisit your saved results and plain-language explanations
                  whenever you need them.
                </p>
              </div>

              <button
                type="button"
                className="reports-back-button"
                onClick={returnToHome}
              >
                ← Back to home
              </button>
            </div>

            {reportsError && (
              <div className="error reports-error" role="alert">
                {reportsError}
              </div>
            )}

            {activeView === 'reports' && (
              <>
                <div className="reports-toolbar">
                  <span>
                    {savedReports.length} saved {savedReports.length === 1 ? 'report' : 'reports'}
                  </span>
                  <button
                    type="button"
                    className="reports-refresh-button"
                    onClick={fetchReports}
                    disabled={reportsLoading}
                  >
                    {reportsLoading ? 'Refreshing…' : '↻ Refresh'}
                  </button>
                </div>

                {reportsLoading ? (
                  <div className="reports-empty">
                    <span className="reports-empty-icon">◌</span>
                    <h3>Gathering your reports…</h3>
                    <p>Your saved reports will appear here in a moment.</p>
                  </div>
                ) : savedReports.length === 0 ? (
                  <div className="reports-empty">
                    <span className="reports-empty-icon">▤</span>
                    <h3>No saved reports just yet.</h3>
                    <p>
                      Once you process a medical report, it will be stored here
                      so you can return to it later.
                    </p>
                    <a href="#upload" onClick={returnToHome}>
                      Upload your first report ↗
                    </a>
                  </div>
                ) : (
                  <div className="saved-reports-grid">
                    {savedReports.map(report => (
                      <article className="saved-report-card" key={report.id}>
                        <div className="saved-report-icon">▤</div>
                        <div className="saved-report-copy">
                          <h3>{reportListTitle(report)}</h3>
                          <p>{formatReportDate(report.uploaded_at)}</p>
                          <span className="saved-report-language">
                            {report.target_language || 'English'}
                          </span>
                        </div>
                        <div className="saved-report-actions">
                          <button
                            type="button"
                            className="saved-report-open"
                            onClick={() => openSavedReport(report.id)}
                          >
                            View report <span>↗</span>
                          </button>
                          <button
                            type="button"
                            className="saved-report-delete"
                            onClick={() => deleteSavedReport(report.id)}
                          >
                            Delete
                          </button>
                        </div>
                      </article>
                    ))}
                  </div>
                )}
              </>
            )}

            {activeView === 'report' && selectedReport && (() => {
              const savedData = reportDataValue(selectedReport)
              const savedMedicalData = savedData.medical_data || []

              return (
                <div className="saved-report-detail">
                  <div className="saved-detail-top">
                    <div>
                      <span className="saved-detail-label">SAVED MEDICAL REPORT</span>
                      <h3>{reportListTitle(selectedReport)}</h3>
                      <p>
                        {formatReportDate(selectedReport.uploaded_at)}
                        {' · '}
                        {selectedReport.target_language || 'English'}
                      </p>
                    </div>
                    <button
                      type="button"
                      className="reports-back-button"
                      onClick={() => {
                        setActiveView('reports')
                        setSelectedReport(null)
                        fetchReports()
                      }}
                    >
                      ← All reports
                    </button>
                  </div>

                  {savedMedicalData.length > 0 ? (
                    <div className="table-scroll saved-report-table">
                      <table>
                        <thead>
                          <tr>
                            <th>TEST</th>
                            <th>YOUR RESULT</th>
                            <th>REFERENCE RANGE</th>
                            <th>COMPARISON</th>
                          </tr>
                        </thead>
                        <tbody>
                          {savedMedicalData.map((item, index) => (
                            <tr key={index}>
                              <td>{item.test_name || '—'}</td>
                              <td>
                                <b>{item.result ?? '—'}</b>{' '}
                                <small>{item.unit || ''}</small>
                              </td>
                              <td>{item.reference_range || '—'}</td>
                              <td>
                                <span className={`status ${
                                  item.status === 'Within Reference Range' ? 'in' : 'out'
                                }`}>
                                  {item.status || 'Not specified'}
                                </span>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  ) : (
                    <div className="warning">
                      No structured test results were saved for this report.
                    </div>
                  )}

                  <div className="explanations">
                    <article className="explanation-card">
                      <small>01 / SIMPLE ENGLISH</small>
                      <h3>Your report, explained.</h3>
                      <div className="explanation-content">
                        <ReactMarkdown>
                          {savedData.explanation || 'No explanation was saved for this report.'}
                        </ReactMarkdown>
                      </div>
                    </article>

                    <article className="explanation-card translated">
                      <small>
                        02 / {(selectedReport.target_language || 'English').toUpperCase()}
                      </small>
                      <h3>In your language.</h3>
                      <div className="explanation-content">
                        <ReactMarkdown>
                          {savedData.translated_explanation || 'No translated explanation was saved for this report.'}
                        </ReactMarkdown>
                      </div>
                    </article>
                  </div>

                  {savedData.extracted_text && (
                    <details className="extracted-report">
                      <summary>View text extracted from the original report</summary>
                      <pre>{savedData.extracted_text}</pre>
                    </details>
                  )}

                  <div className="saved-detail-footer">
                    <p>
                      Informational support only. This explanation is not a
                      medical diagnosis; discuss results with a qualified clinician.
                    </p>
                    <button
                      type="button"
                      className="saved-report-delete"
                      onClick={() => deleteSavedReport(selectedReport.id)}
                    >
                      Delete this report
                    </button>
                  </div>
                </div>
              )
            })()}

            {activeView === 'report' && !selectedReport && !reportsError && (
              <div className="reports-empty">
                <h3>Loading your saved report…</h3>
              </div>
            )}
          </section>
        )}

      </main>

      {/* FOOTER */}
      <footer>
        <div className="footer-main">
          <Brand />

          <p>
            Making medical information<br />
            a little easier to understand.
          </p>

          <a href="#home">Back to top ↑</a>
        </div>

        <div className="footer-bottom">
          <span>
            © 2026 MediTranslate · A student-built project
          </span>

          <span>
            Built with care, clarity & curiosity.
          </span>
        </div>
      </footer>

      {/* IMAGE PREVIEW MODAL */}
      {previewImage && prescriptionFile && (
        <div
          className="image-modal"
          onClick={() => setPreviewImage(false)}
          role="dialog"
          aria-modal="true"
          aria-label="Original prescription image"
        >
          <button
            type="button"
            className="image-modal-close"
            onClick={() => setPreviewImage(false)}
            aria-label="Close image preview"
          >
            ×
          </button>

          <img
            src={URL.createObjectURL(prescriptionFile)}
            alt="Original handwritten prescription enlarged"
            onClick={e => e.stopPropagation()}
          />

          <p>
            Original prescription · Check the handwriting
            with your prescribing doctor.
          </p>
        </div>
      )}

    </div>
  )
}

export default App
