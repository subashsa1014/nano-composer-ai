import { useState } from 'react';

const workspaces = ['XML Editing', 'Typesetting', 'Tables', 'Mathematics', 'Proofreading', 'Quality Control', 'Production'];

const sampleXml = `<article>
  <front>
    <article-meta>
      <title-group>
        <article-title>Adaptive Publishing Systems</article-title>
      </title-group>
    </article-meta>
  </front>
  <body>
    <sec><title>Introduction</title><p>Professional document composition.</p></sec>
  </body>
</article>`;

export default function App() {
  const [workspace, setWorkspace] = useState('Typesetting');
  const [dark, setDark] = useState(true);
  const [tabs, setTabs] = useState(['article.xml', 'chapter-01.xml']);
  const [activeTab, setActiveTab] = useState('article.xml');

  return (
    <div className={dark ? 'app dark' : 'app light'}>
      <header className="titlebar"><span>NANO COMPOSER AI</span><span className="autosave">● Saved</span></header>
      <nav className="menu"><b>File</b><b>Edit</b><b>View</b><b>Insert</b><b>Format</b><b>Layout</b><b>Page</b><b>XML</b><b>Table</b><b>Math</b><b>References</b><b>Tools</b><b>Window</b><b>Help</b></nav>
      <div className="ribbon">
        <button onClick={() => setTabs([...tabs, `document-${tabs.length + 1}.xml`])}>New</button>
        <button>Open</button>
        <button>Save</button>
        <button>Undo</button>
        <button>Redo</button>
        <button onClick={() => setDark(!dark)}>Theme</button>
        <span className="zoom">84%</span>
      </div>
      <main className="workbench">
        <aside className="left">
          <div className="panel-title">Document</div>
          <div className="tree"><b>▾ article.xml</b><small>front</small><small>body</small><small>references</small></div>
          <div className="panel-title">Thumbnails</div>
          <div className="thumbnail"><span>1</span></div>
        </aside>
        <section className="center">
          <div className="tabs">{tabs.map(tab => <button key={tab} className={activeTab === tab ? 'active' : ''} onClick={() => setActiveTab(tab)}>{tab}<span>×</span></button>)}</div>
          <div className="workspace-tabs">{workspaces.map(name => <button key={name} className={workspace === name ? 'active' : ''} onClick={() => setWorkspace(name)}>{name}</button>)}</div>
          {workspace === 'XML Editing' ? <textarea className="xml-editor" defaultValue={sampleXml} spellCheck={false} /> : (
            <div className="canvas-wrap"><div className="ruler horizontal"/><div className="page"><article><h1>Adaptive Publishing Systems</h1><p className="author">Research Article</p><hr/><h2>Introduction</h2><p>Professional scientific typesetting with controlled text flow, style systems, automatic pagination, and vector PDF composition.</p><p>Lorem ipsum dolor sit amet, consectetur adipiscing elit. Integer posuere erat a ante venenatis dapibus posuere velit aliquet.</p></article></div></div>
          )}
        </section>
        <aside className="right">
          <div className="panel-title">Inspector</div>
          <label>Font<select><option>Source Serif 4</option><option>IBM Plex Sans</option></select></label>
          <div className="two"><label>Size<input defaultValue="10 pt"/></label><label>Leading<input defaultValue="12 pt"/></label></div>
          <label>Alignment<select><option>Justified</option><option>Left</option><option>Centered</option></select></label>
          <div className="properties"><b>Paragraph</b><div>Keep with next <input type="checkbox" /></div><div>Widow / orphan 2 / 2</div></div>
        </aside>
      </main>
      <footer className="statusbar"><span>Page 1 of 1</span><span>{workspace}</span><span>UTF-8 · JATS 1.3</span><span>Zoom 84%</span></footer>
    </div>
  );
}
