import { useEffect, useRef, useState } from 'react';
import { chooseXmlFile, writeTextFile } from './desktop';

const API = 'http://127.0.0.1:8000';
const workspaces = ['XML Editing', 'Typesetting', 'Tables', 'Mathematics', 'Proofreading', 'Quality Control', 'Production'];
const menus = ['File', 'Edit', 'View', 'Insert', 'Format', 'Layout', 'Page', 'XML', 'Table', 'Math', 'References', 'Tools', 'Window', 'Help'];

const sampleXml = `<article xmlns="http://example.org/jats">
  <front>
    <article-meta>
      <title-group><article-title>Adaptive Publishing Systems</article-title></title-group>
      <contrib-group><contrib><name><surname>Research</surname><given-names>Author</given-names></name></contrib></contrib-group>
      <abstract><p>Vector typesetting and validated XML publishing in a professional desktop workstation.</p></abstract>
    </article-meta>
  </front>
  <body>
    <sec id="introduction"><title>Introduction</title>
      <p>Professional scientific publishing requires reproducible composition, strict structural validation, and print-ready output.</p>
      <p>Nano Composer AI connects JATS/XML editing to pagination, quality assurance and vector PDF production.</p>
    </sec>
  </body>
  <back><ref-list><ref id="ref1"><mixed-citation>Publication standards reference.</mixed-citation></ref></ref-list></back>
</article>`;

type Tab = { name: string; xml: string; dirty: boolean; path?: string };
type Finding = { severity?: string; code?: string; message?: string; description?: string };

async function api(path: string, body?: unknown) {
  const response = await fetch(API + path, {
    method: body ? 'POST' : 'GET',
    headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!response.ok) throw new Error(await response.text());
  return response.json();
}

export default function App() {
  const [workspace, setWorkspace] = useState('Typesetting');
  const [dark, setDark] = useState(true);
  const [tabs, setTabs] = useState<Tab[]>([{ name: 'article.xml', xml: sampleXml, dirty: false }]);
  const [active, setActive] = useState(0);
  const [zoom, setZoom] = useState(84);
  const [page, setPage] = useState(1);
  const [findings, setFindings] = useState<Finding[]>([]);
  const [xpath, setXpath] = useState('//article-title');
  const [xpathResult, setXpathResult] = useState('');
  const [font, setFont] = useState('Source Serif 4');
  const [fontSize, setFontSize] = useState(10);
  const [leading, setLeading] = useState(12);
  const [alignment, setAlignment] = useState('Justified');
  const [status, setStatus] = useState('Ready');
  const [output, setOutput] = useState('No findings');
  const [leftVisible, setLeftVisible] = useState(true);
  const [rightVisible, setRightVisible] = useState(true);
  const history = useRef<string[]>([]);
  const current = tabs[active];

  useEffect(() => {
    const saved = localStorage.getItem('nano-composer-autosave');
    if (saved) {
      try {
        const tab = JSON.parse(saved) as Tab;
        setTabs([tab]);
      } catch { /* ignore damaged recovery data */ }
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
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 's') { event.preventDefault(); saveTab(); }
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'n') { event.preventDefault(); newTab(); }
      if ((event.ctrlKey || event.metaKey) && event.key === '+') { event.preventDefault(); setZoom(z => Math.min(200, z + 10)); }
      if ((event.ctrlKey || event.metaKey) && event.key === '-') { event.preventDefault(); setZoom(z => Math.max(40, z - 10)); }
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'o') { event.preventDefault(); openXml(); }
    };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  });

  const updateXml = (xml: string) => {
    if (!current) return;
    if (history.current[history.current.length - 1] !== current.xml) history.current.push(current.xml);
    setTabs(items => items.map((tab, index) => index === active ? { ...tab, xml, dirty: true } : tab));
  };

  const undo = () => {
    const previous = history.current.pop();
    if (previous !== undefined) setTabs(items => items.map((tab, index) => index === active ? { ...tab, xml: previous, dirty: true } : tab));
  };

  const newTab = () => {
    const index = tabs.length + 1;
    setTabs(items => [...items, { name: `document-${index}.xml`, xml: '<article><front/><body><sec><title>New section</title><p></p></sec></body></article>', dirty: false }]);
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
    } catch (error) {
      setStatus(error instanceof Error ? error.message : 'Unable to open file');
    }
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
        const link = document.createElement('a'); link.href = url; link.download = current.name; link.click(); URL.revokeObjectURL(url);
        setStatus('Downloaded XML');
      }
      setTabs(items => items.map((tab, i) => i === active ? { ...tab, dirty: false } : tab));
    } catch (error) {
      setStatus(error instanceof Error ? error.message : 'Unable to save file');
    }
  };

  const validateXml = async () => {
    if (!current) return;
    setStatus('Validating…');
    try {
      const result = await api('/jats/validate', { xml: current.xml });
      setFindings(result.issues.map((issue: Finding) => ({ ...issue, severity: issue.severity || 'error' })));
      setOutput(result.valid ? 'XML structure is valid' : `${result.issues.length} XML issue(s)`);
      setWorkspace('Quality Control');
    } catch (error) { setOutput(error instanceof Error ? error.message : 'Publishing service unavailable'); }
  };

  const runXpath = async () => {
    if (!current) return;
    try {
      const result = await api('/jats/xpath', { xml: current.xml, expression: xpath });
      setXpathResult(JSON.stringify(result.results, null, 2));
    } catch (error) { setXpathResult(error instanceof Error ? error.message : 'XPath failed'); }
  };

  const runQa = async () => {
    if (!current) return;
    setStatus('Running quality assurance…');
    try {
      const result = await api('/qa/inspect', { xml: current.xml, body: 'Professional document composition', missing_assets: [] });
      setFindings(result.findings); setOutput(`${result.findings.length} QA finding(s)`);
      setWorkspace('Quality Control');
    } catch (error) { setOutput(error instanceof Error ? error.message : 'Publishing service unavailable'); }
  };

  const paginate = async () => {
    if (!current) return;
    try {
      const title = current.xml.match(/<article-title[^>]*>([^<]+)</)?.[1] || current.name;
      const body = current.xml.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
      const result = await api('/typesetting/paginate', { title, body });
      setPage(1); setOutput(`${result.pageCount} page(s) · ${result.overflow ? 'overflow' : 'no overflow'} `);
      setWorkspace('Typesetting');
    } catch (error) { setOutput(error instanceof Error ? error.message : 'Publishing service unavailable'); }
  };

  const composePdf = async () => {
    if (!current) return;
    setStatus('Composing vector PDF…');
    try {
      const title = current.xml.match(/<article-title[^>]*>([^<]+)</)?.[1] || current.name;
      const body = current.xml.replace(/<[^>]+>/g, '\n').replace(/\n+/g, '\n').trim();
      const result = await api('/pdf/compose', { title, body, output_path: 'nano-composer-output.pdf' });
      setOutput(`Vector PDF created: ${result.path} (${result.bytes} bytes)`);
      setWorkspace('Production');
    } catch (error) { setOutput(error instanceof Error ? error.message : 'Publishing service unavailable'); }
  };

  const exportHtml = async () => {
    if (!current) return;
    try {
      const result = await api('/exports/html', { xml: current.xml, title: current.name });
      const blob = new Blob([result.html], { type: 'text/html' });
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a'); link.href = url; link.download = `${current.name}.html`; link.click(); URL.revokeObjectURL(url);
      setOutput('HTML export downloaded');
    } catch (error) { setOutput(error instanceof Error ? error.message : 'Publishing service unavailable'); }
  };

  const runMenuAction = (menu: string) => {
    if (menu === 'File') openXml();
    if (menu === 'Edit') undo();
    if (menu === 'XML') validateXml();
    if (menu === 'Layout') paginate();
    if (menu === 'Tools') runQa();
    if (menu === 'View') setDark(value => !value);
  };

  return (
    <div className={dark ? 'app dark' : 'app light'}>
      <header className="titlebar"><span>NANO COMPOSER AI</span><span className="autosave">● {status}</span></header>
      <nav className="menu" aria-label="Application menu">{menus.map(menu => <button key={menu} onClick={() => runMenuAction(menu)}>{menu}</button>)}</nav>
      <div className="ribbon">
        <button onClick={newTab} title="New document (Ctrl+N)">New</button>
        <button onClick={openXml} title="Open XML (Ctrl+O)">Open</button>
        <button onClick={saveTab} title="Save (Ctrl+S)">Save</button>
        <button onClick={undo}>Undo</button>
        <button onClick={() => setDark(v => !v)}>Theme</button>
        <button onClick={paginate}>Paginate</button>
        <button onClick={runQa}>QA</button>
        <button onClick={composePdf}>Export PDF</button>
        <button onClick={exportHtml}>Export HTML</button>
        <button className="panel-toggle" onClick={() => setLeftVisible(v => !v)}>Left</button>
        <button className="panel-toggle" onClick={() => setRightVisible(v => !v)}>Right</button>
        <div className="zoom-controls"><button onClick={() => setZoom(z => Math.max(40, z - 10))}>−</button><span>{zoom}%</span><button onClick={() => setZoom(z => Math.min(200, z + 10))}>+</button></div>
      </div>
      <main className={`workbench ${leftVisible ? '' : 'hide-left'} ${rightVisible ? '' : 'hide-right'}`}>
        {leftVisible && <aside className="left">
          <div className="panel-title">Document</div>
          <div className="tree"><b>▾ {current?.name}</b><small>front / article-meta</small><small>body / sections</small><small>back / references</small></div>
          <div className="panel-title">Thumbnails</div>
          <div className="thumbnails">{[1,2,3].map(n => <button key={n} className={page === n ? 'selected' : ''} onClick={() => setPage(n)}><span>{n}</span></button>)}</div>
        </aside>}
        <section className="center">
          <div className="tabs">{tabs.map((tab, index) => <button key={`${tab.name}-${index}`} className={active === index ? 'active' : ''} onClick={() => setActive(index)}>{tab.dirty ? '● ' : ''}{tab.name}<span role="button" onClick={event => { event.stopPropagation(); closeTab(index); }}>×</span></button>)}</div>
          <div className="workspace-tabs">{workspaces.map(name => <button key={name} className={workspace === name ? 'active' : ''} onClick={() => setWorkspace(name)}>{name}</button>)}</div>
          {workspace === 'XML Editing' ? <div className="xml-workspace">
            <textarea className="xml-editor" value={current?.xml || ''} onChange={event => updateXml(event.target.value)} spellCheck={false} />
            <div className="xpath"><input value={xpath} onChange={event => setXpath(event.target.value)} aria-label="XPath expression"/><button onClick={runXpath}>Run XPath</button><pre>{xpathResult}</pre></div>
          </div> : <div className="canvas-wrap">
            <div className="ruler horizontal" />
            <div className="page" style={{ transform: `scale(${zoom / 100})`, transformOrigin: 'top center' }}>
              <article>
                <div className="page-meta">JOURNAL · 2026</div>
                <h1>{current?.xml.match(/<article-title[^>]*>([^<]+)</)?.[1] || 'Untitled article'}</h1>
                <p className="author">Research Article</p><hr />
                <h2>Introduction</h2>
                <p className="body-copy">Professional scientific publishing requires reproducible composition, strict structural validation and print-ready output.</p>
                <p className="body-copy">Nano Composer AI integrates JATS/XML editing with automatic pagination and vector PDF production.</p>
                <div className="equation">∑<sub>i=1</sub><sup>n</sup> x<sub>i</sub> = x<sub>1</sub> + x<sub>2</sub> + ··· + x<sub>n</sub> <span>(1)</span></div>
                <div className="figure-placeholder">Figure 1 — Publication composition workflow</div>
              </article>
            </div>
          </div>}
        </section>
        {rightVisible && <aside className="right">
          <div className="panel-title">Inspector</div>
          <label>Font<select value={font} onChange={event => setFont(event.target.value)}><option>Source Serif 4</option><option>IBM Plex Sans</option><option>Times-Roman</option></select></label>
          <div className="two"><label>Size<input type="number" value={fontSize} onChange={event => setFontSize(Number(event.target.value))}/></label><label>Leading<input type="number" value={leading} onChange={event => setLeading(Number(event.target.value))}/></label></div>
          <label>Alignment<select value={alignment} onChange={event => setAlignment(event.target.value)}><option>Justified</option><option>Left</option><option>Centered</option><option>Right</option></select></label>
          <div className="properties"><b>Paragraph</b><label><span>Keep with next</span><input type="checkbox" /></label><div>Widow / orphan 2 / 2</div><div>Font: {font}</div><div>{fontSize} pt / {leading} pt</div><div>{alignment}</div></div>
          <div class="panel-title">Quality findings</div>
          <div className="findings">{findings.length ? findings.slice(0, 12).map((finding, index) => <div key={index} className={finding.severity || 'warning'}><b>{finding.code || 'Finding'}</b><span>{finding.message || finding.description}</span></div>) : <div className="finding-ok">{output}</div>}</div>
        </aside>}
      </main>
      <footer className="statusbar"><span>Page {page} of 3</span><span>{workspace}</span><span>UTF-8 · JATS 1.3</span><span>{status}</span></footer>
    </div>
  );
}
