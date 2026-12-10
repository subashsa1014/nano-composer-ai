import { describe, expect, it } from 'vitest';
import { extractArticleTitle, stripXmlMarkup } from './workspace';

describe('publishing workspace helpers', () => {
  it('extracts an article title', () => {
    expect(extractArticleTitle('<article-title>Adaptive Systems</article-title>', 'Untitled')).toBe('Adaptive Systems');
  });

  it('uses the fallback title', () => {
    expect(extractArticleTitle('<article/>', 'article.xml')).toBe('article.xml');
  });

  it('creates plain text from XML markup', () => {
    expect(stripXmlMarkup('<article><p>Hello   <b>world</b></p></article>')).toBe('Hello world');
  });
});
