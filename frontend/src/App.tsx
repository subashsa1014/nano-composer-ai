import { useEffect, useRef, useState } from 'react';
import { chooseXmlFile, writeTextFile } from './desktop';
import { extractArticleTitle, stripXmlMarkup } from './workspace';

const API = (import.meta.env.VITE_API_URL as string | undefined) || 'http://127.0.0.1:8000';
const workspaces = ['XML Editing', 'Typesetting', 'Tables', 'Mathematics', 'Proofreading', 'Quality Control', 'Production'];
const menus = ['File', 'Edit', 'View', 'Insert', 'Format', 'Layout', 'Page', 'XML', 'Table', 'Math', 'References', 'Tools', 'Window', 'Help'];

const sampleXml = `<article xmlns="http://example.org/jats"><front><article-meta><title-group><article-title>Adaptive Publishing Systems</article-title></title-group></article-meta></front><body><sec><title>Introduction</title><p>Artificial intelligence can assist scientific publishing while preserving explicit human approval and source traceability.</p></sec></body></article>`;

type Tab = { name: string; xml: string; dirty: boolean; path?: string };
type Finding = { severity?: string; code?: string; message?: string; description?: string };
type QcCorrection = {
  id: string;
  kind: string;
  before: string;
  after: string;
  confidence: number;
  page?: number;
  approved: boolean;
};

async function api(path: string, body?: unknown) {
  const response = await fetch(API + path, {
    method: body ? 'POST' : 'GET',
    headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!response.ok) throw new Error(await response.text());
  return response.json();
}

async function readFileBase64(file: File) {
  const bytes = await file.arrayBuffer();
  let binary = '';
  const chunk = new Uint8Array(bytes);
  for (let i = 0; i < chunk.length; i += 8192) {
    binary += String.fromCharCode(...chunk.slice(i, i + 8192));
  }
  return btoa(binary);
}

async function downloadComposedPdf(xml: string, filename: string) {
  const response = await fetch(`${API}/pdf/compose-jats`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ xml }),
  });
  if (!response.ok) throw new Error(await response.text());
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export default function App() {
  const [workspace, setWorkspace] = useState('Typesetting');
  const [dark, setDark] = useState(true);
  const [tabs, setTabs] = useState<Tab[]>([{ name: 'article.xml', xml: sampleXml, dirty: false }]);
  const [active, setActive] = useState(0);
  const [zoom, setZoom] = useState(84);
  const [page, setPage] = useState(1);
  const [columns, setColumns] = useState(1);
  const [findings, setFindings] = useState<Finding[]>([]);
  const [xpath, setXpath] = useState('//article-title');
  const [xpathResult, setXpathResult] = useState('');
  const [font, setFont] = useState('Source Serif 4');
  const [fontSize, setFontSize] = useState(10);
  const [leading, setLeading] = useState(12);
  const [alignment, setAlignment] = useState('Justified');
  const [status, setStatus] = useState('Ready');
  const [output, setOutput] = useState('No findings');
  const [qcOriginalPdf, setQcOriginalPdf] = useState('');
  const [qcCorrectedPdf, setQcCorrectedPdf] = useState('');
  const [qcCorrections, setQcCorrections] = useState<QcCorrection[]>([]);
  const [leftVisible, setLeftVisible] = useState(true);
  const [rightVisible, setRightVisible] = useState(true);
  const [pageCount, setPageCount] = useState(3);
  const history = useRef<string[]>([]);
  const current = tabs[active];

  useEffect(() => {
    const saved = localStorage.getItem('nano-composer-autosave');
    if (saved) {
      try { setTabs([JSON.parse(saved) as Tab]); } catch { /* preserve a fresh document */ }
    }
  }, []);

  useEffect(() => {
    if (!current) return;
    localStorage.setItem('nano-composer-autosave', JSON.stringify(current));
    const timer = window.setTimeout(() => setStatus(current.dirty ? 'Autosaved' : 'Saved'), 500);
    return () => window.clearTimeout(timer);
  }, [current?.xml, current?.dirty]);

  useEffect(() => {
    const handler = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 's') { event.preventDefault(); void saveTab(); }
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'n') { event.preventDefault(); newTab(); }
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'o') { event.preventDefault(); void openXml(); }
      if ((event.ctrlKey || event.metaKey) && event.key === '+') { event.preventDefault(); setZoom(z => Math.min(200, z + 10)); }
      if ((event.ctrlKey || event.metaKey) && event.key === '-') { event.preventDefault(); setZoom(z => Math.max(40, z - 10)); }
    };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  });

  const updateXml = (xml: string) => {
    if (!current) return;
    if (history.current.at(-1) !== current.xml) history.current.push(current.xml);
    setTabs(items => items.map((tab, index) => index === active ? { ...tab, xml, dirty: true } : tab));
  };

  const undo = () => {
    const previous = history.current.pop();
    if (previous !== undefined) setTabs(items => items.map((tab, index) => index === active ? { ...tab, xml: previous, dirty: true } : tab));
  };

  const newTab = () => {
    setTabs(items => [...items, { name: `document-${items.length + 1}.xml`, xml: '<article><front/><body><sec><title>New section</title><p></p></sec></body></article>', dirty: false }]);
    setActive(tabs.length);
  };

  const openXml = async () => {
    try {
      const selected = await chooseXmlFile();
      if (!selected) return;
      const name = selected.path.split(/[\\/]/).pop() || 'document.xml';
      setTabs(items => [...items, { name, xml: selected.content, dirty: false, path: selected.path }]);
      setActive(tabs.length);
      setStatus(`Opened ${name}`);
    } catch (error) { setStatus(error instanceof Error ? error.message : 'Unable to open file'); }
  };

  const closeTab = (index: number) => {
    if (tabs.length === 1) return;
    setTabs(items => items.filter((_, i) => i !== index));
    setActive(i => i >= index ? Math.max(0, i - 1) : i);
  };

  const saveTab = async () => {
    if (!current) return;
    try {
      if (current.path) {
        await writeTextFile(current.path, current.xml);
        setStatus('Saved');
      } else {
        const blob = new Blob([current.xml], { type: 'application/xml' });
        const url = URL.createObjectURL(blob);
        const link = document.createElement('a');
        link.href = url; link.download = current.name; link.click(); URL.revokeObjectURL(url);
        setStatus('Downloaded XML');
      }
      setTabs(items => items.map((tab, i) => i === active ? { ...tab, dirty: false } : tab));
    } catch (error) { setStatus(error instanceof Error ? error.message : 'Unable to save file'); }
  };

  const validateXml = async () => {
    if (!current) return;
    setStatus('Validating…');
    try {
      const result = await api('/jats/validate', { xml: current.xml });
      setFindings(result.issues.map((issue: Finding) => ({ ...issue, severity: issue.severity || 'error' })));
      setOutput(result.valid ? 'XML structure is valid' : `${result.issues.length} XML issue(s)`);
      setWorkspace('Quality Control');
    } catch (error) {
      setOutput(error instanceof Error ? error.message : 'Publishing service unavailable');
      setStatus('XML validation failed');
    }
  };

  const runXpath = async () => {
    if (!current) return;
    try { const result = await api('/jats/xpath', { xml: current.xml, expression: xpath }); setXpathResult(JSON.stringify(result.results, null, 2)); }
    catch (error) { setXpathResult(error instanceof Error ? error.message : 'XPath failed'); }
  };

  const runQa = async () => {
    if (!current) return;
    await inspectXml(current.xml);
  };

  const inspectXml = async (xml: string): Promise<number | null> => {
    setStatus('Running quality assurance…');
    try {
      const result = await api('/qa/inspect', { xml, body: stripXmlMarkup(xml), missing_assets: [] });
      setFindings(result.findings);
      setOutput(`${result.findings.length} quality finding(s)`);
      setStatus('Quality assurance complete');
      return result.findings.length;
    } catch (error) {
      setOutput(error instanceof Error ? error.message : 'Publishing service unavailable');
      setStatus('Quality assurance failed');
    }
    return null;
  };

  const paginate = async () => {
    if (!current) return;
    try {
      const title = extractArticleTitle(current.xml, current.name);
      const body = stripXmlMarkup(current.xml);
      const result = await api('/typesetting/paginate', { title, body, columns, gutter_mm: 5, header: title, footer: 'Page {page}' });
      setPageCount(result.pageCount || 1);
      setOutput(`${result.pageCount} page(s); ${result.overflow ? 'overflow detected' : 'no frame overflow'}`);
    } catch (error) {
      setOutput(error instanceof Error ? error.message : 'Publishing service unavailable');
      setStatus('Pagination failed');
    }
  };

  const composePdf = async () => {
    if (!current) return;
    await composePdfForXml(current.xml, current.name);
  };

  const composePdfForXml = async (xml: string, sourceName: string, findingCount?: number) => {
    setStatus('Composing vector PDF…');
    try {
      const filename = `${sourceName.replace(/\.(docx|xml)$/i, '') || 'manuscript'}.pdf`;
      await downloadComposedPdf(xml, filename);
      setOutput(`Composed PDF downloaded${findingCount === undefined ? '' : ` · ${findingCount} QC finding(s)`}`);
      setStatus('PDF ready');
    } catch (error) {
      setOutput(error instanceof Error ? error.message : 'Publishing service unavailable');
      setStatus('PDF composition failed');
    }
  };

  const importManuscript = async (file?: File) => {
    if (!file) return;
    setStatus('Importing manuscript…');
    try {
      let xml: string;
      let warnings: string[] = [];
      if (file.name.toLowerCase().endsWith('.xml')) {
        xml = await file.text();
      } else if (file.name.toLowerCase().endsWith('.docx')) {
        const imported = await api('/manuscript/import', {
          filename: file.name,
          data_base64: await readFileBase64(file),
        });
        xml = imported.xml;
        warnings = imported.warnings || [];
      } else {
        throw new Error('Choose a Microsoft Word .docx or JATS .xml manuscript');
      }

      const tabName = file.name.replace(/\.docx$/i, '.xml');
      setTabs(items => [...items, { name: tabName, xml, dirty: !file.name.toLowerCase().endsWith('.xml') }]);
      setActive(tabs.length);
      setWorkspace('Quality Control');
      setQcCorrections([]);
      setOutput(warnings.join(' '));
      const findingCount = await inspectXml(xml);
      if (findingCount !== null) {
        await composePdfForXml(xml, file.name, findingCount);
        if (warnings.length) {
          setOutput(`Composed PDF downloaded · ${findingCount} QC finding(s) · ${warnings.join(' ')}`);
        }
      }
    } catch (error) {
      setOutput(error instanceof Error ? error.message : 'Unable to import manuscript');
      setStatus('Manuscript import failed');
    }
  };

  const selectQcPdf = async (kind: 'original' | 'corrected', file?: File) => {
    if (!file) return;
    try {
      const encoded = await readFileBase64(file);
      if (kind === 'original') setQcOriginalPdf(encoded);
      else setQcCorrectedPdf(encoded);
      setStatus(`${kind === 'original' ? 'Original' : 'Corrected'} PDF selected`);
    } catch (error) { setStatus(error instanceof Error ? error.message : 'Unable to read PDF'); }
  };

  const compareQcPdfs = async () => {
    if (!qcOriginalPdf || !qcCorrectedPdf) {
      setOutput('Select both the original and corrected PDFs');
      return;
    }
    setStatus('Matching AI corrections…');
    try {
      const result = await api('/qc/corrections/compare', {
        original_pdf: qcOriginalPdf,
        corrected_pdf: qcCorrectedPdf,
      });
      setQcCorrections((result.corrections as QcCorrection[]).map(item => ({ ...item, approved: false })));
      setOutput(`${result.count} correction(s) found; no changes are applied`);
      setStatus('Corrections ready for review');
    } catch (error) { setOutput(error instanceof Error ? error.message : 'PDF comparison failed'); }
  };

  const toggleQcCorrection = (id: string) => {
    setQcCorrections(items => items.map(item => item.id === id ? { ...item, approved: !item.approved } : item));
  };

  const clearQcCorrections = () => {
    setQcCorrections([]);
    setOutput('All matched corrections cleared');
    setStatus('Corrections cleared');
  };

  const applyQcCorrections = async () => {
    if (!current) return;
    const approvedIds = qcCorrections.filter(item => item.approved).map(item => item.id);
    if (!approvedIds.length) {
      setOutput('Approve at least one correction before applying');
      return;
    }
    setStatus('Applying approved corrections…');
    try {
      const result = await api('/qc/corrections/apply', {
        xml: current.xml,
        corrections: qcCorrections,
        approved_ids: approvedIds,
      });
      updateXml(result.xml);
      setOutput(`${result.applied} approved correction(s) applied to XML`);
      setStatus('QC corrections applied');
    } catch (error) { setOutput(error instanceof Error ? error.message : 'Unable to apply corrections'); }
  };

  const exportHtml = async () => {
    if (!current) return;
    try {
      const result = await api('/exports/html', { xml: current.xml, title: current.name });
      const blob = new Blob([result.html], { type: 'text/html' });
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a'); link.href = url; link.download = 'article.html'; link.click(); URL.revokeObjectURL(url);
    } catch (error) { setOutput(error instanceof Error ? error.message : 'Publishing service unavailable'); }
  };

  const runMenuAction = (menu: string) => {
    if (menu === 'File') void openXml();
    if (menu === 'Edit') undo();
    if (menu === 'XML') void validateXml();
    if (menu === 'Layout') void paginate();
    if (menu === 'Tools') void runQa();
    if (menu === 'View') setDark(value => !value);
  };

  return <div className={dark ? 'app dark' : 'app light'}>
    <header className="titlebar"><span>NANO COMPOSER AI</span><span className="autosave">● {status}</span></header>
    <nav className="menu" aria-label="Application menu">{menus.map(menu => <button key={menu} onClick={() => runMenuAction(menu)}>{menu}</button>)}</nav>
    <div className="ribbon">
      <button onClick={newTab}>New</button><button onClick={() => void openXml()} title="Open XML (Ctrl+O)">Open</button><button onClick={() => void saveTab()} title="Save (Ctrl+S)">Save</button>
      <button onClick={() => void validateXml()}>Validate</button><button onClick={() => void runQa()}>QA</button><button onClick={() => void paginate()}>Paginate</button><button onClick={() => void composePdf()}>PDF</button><button onClick={() => void exportHtml()}>HTML</button>
      <button onClick={() => setLeftVisible(v => !v)}>Left</button><button onClick={() => setRightVisible(v => !v)}>Right</button>
      <div className="zoom-controls"><button onClick={() => setZoom(z => Math.max(40, z - 10))}>−</button><span>{zoom}%</span><button onClick={() => setZoom(z => Math.min(200, z + 10))}>+</button></div>
    </div>
    <main className={`workbench ${leftVisible ? '' : 'hide-left'} ${rightVisible ? '' : 'hide-right'}`}>
      {leftVisible && <aside className="left"><div className="panel-title">Document</div><div className="tree"><b>▾ {current?.name}</b><small>front / article-meta</small><small>body / sections</small></div><div className="thumbnails">{Array.from({ length: pageCount }, (_, i) => i + 1).map(n => <button key={n} className={page === n ? 'active' : ''} onClick={() => setPage(n)}><span>{n}</span></button>)}</div></aside>}
      <section className="center">
        <div className="tabs">{tabs.map((tab, index) => <button key={`${tab.name}-${index}`} className={active === index ? 'active' : ''} onClick={() => setActive(index)}>{tab.dirty ? '● ' : ''}{tab.name}<span onClick={event => { event.stopPropagation(); closeTab(index); }}>×</span></button>)}</div>
        <div className="workspace-tabs">{workspaces.map(name => <button key={name} className={workspace === name ? 'active' : ''} onClick={() => setWorkspace(name)}>{name}</button>)}</div>
        {workspace === 'XML Editing' ? <div className="xml-workspace"><textarea className="xml-editor" value={current?.xml || ''} onChange={event => updateXml(event.target.value)} spellCheck={false} /><div className="xpath"><input value={xpath} onChange={event => setXpath(event.target.value)} /><button onClick={() => void runXpath()}>Run XPath</button><pre>{xpathResult}</pre></div></div> :
          workspace === 'Quality Control' ? <div className="qc-workspace">
            <div className="findings">
              <h3>Quality Control</h3>
              {findings.map((finding, i) => <div className={finding.severity || 'info'} key={i}><b>{finding.code || finding.severity}</b><span>{finding.message || finding.description}</span></div>)}
            </div>
            <div className="qc-corrections">
              <h3>AI PDF Corrections</h3>
              <label className="manuscript-import">Import original manuscript (.docx or .xml)
                <input type="file" accept=".docx,.xml,application/vnd.openxmlformats-officedocument.wordprocessingml.document,application/xml,text/xml" onChange={event => { void importManuscript(event.target.files?.[0]); event.target.value = ''; }} />
              </label>
              <div className="qc-files">
                <label>Original PDF<input type="file" accept="application/pdf" onChange={event => void selectQcPdf('original', event.target.files?.[0])} /></label>
                <label>Corrected PDF<input type="file" accept="application/pdf" onChange={event => void selectQcPdf('corrected', event.target.files?.[0])} /></label>
              </div>
              <button className="qc-action" onClick={() => void compareQcPdfs()} disabled={!qcOriginalPdf || !qcCorrectedPdf}>Match Corrections</button>
              <button className="qc-action" onClick={clearQcCorrections} disabled={!qcCorrections.length}>Clear All Corrections</button>
              <div className="qc-list">
                {qcCorrections.map(correction => <label className="qc-correction" key={correction.id}>
                  <input type="checkbox" checked={correction.approved} onChange={() => toggleQcCorrection(correction.id)} />
                  <span><b>{correction.kind}{correction.page ? ` · page ${correction.page}` : ''}</b>
                    <small>{correction.before ? `“${correction.before}” → ` : ''}{correction.after ? `“${correction.after}”` : '(delete)'}</small>
                    <em>{Math.round(correction.confidence * 100)}% match</em>
                  </span>
                </label>)}
                {!qcCorrections.length && <p>No PDF corrections matched yet.</p>}
              </div>
              <button className="qc-action" onClick={() => void applyQcCorrections()} disabled={!qcCorrections.some(item => item.approved)}>Apply Approved to XML</button>
            </div>
          </div> :
          <div className="canvas-wrap"><div className="ruler horizontal">{Array.from({ length: 13 }, (_, i) => <span key={i}>{i * 10}</span>)}</div><div className="page" style={{ transform: `scale(${zoom / 100})`, transformOrigin: 'top center' }}><article><h1>{extractArticleTitle(current?.xml || '', 'Untitled article')}</h1><div style={{ columns }}>{stripXmlMarkup(current?.xml || '').split(/\. /).map((text, i) => <p key={i}>{text}{i === 0 ? '.' : ''}</p>)}</div></article></div></div>}
      </section>
      {rightVisible && <aside className="right"><div className="panel-title">Inspector</div><label>Font<select value={font} onChange={event => setFont(event.target.value)}><option>Source Serif 4</option><option>Georgia</option><option>Times New Roman</option></select></label><label>Size (pt)<input type="number" value={fontSize} onChange={event => setFontSize(Number(event.target.value))} /></label><label>Leading (pt)<input type="number" value={leading} onChange={event => setLeading(Number(event.target.value))} /></label><label>Alignment<select value={alignment} onChange={event => setAlignment(event.target.value)}><option>Justified</option><option>Left</option><option>Centered</option><option>Right</option></select></label><label>Columns<select value={columns} onChange={event => setColumns(Number(event.target.value))}><option value="1">1 column</option><option value="2">2 columns</option><option value="3">3 columns</option></select></label><div className="output">{output}</div></aside>}
    </main>
    <footer className="statusbar"><span>Page {page} of {pageCount}</span><span>{workspace}</span><span>UTF-8 · JATS 1.3</span><span>{status}</span></footer>
  </div>;
}
