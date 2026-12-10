export function extractArticleTitle(xml: string, fallback: string) {
  const match = xml.match(/<article-title[^>]*>([^<]+)</i);
  return match?.[1]?.trim() || fallback;
}

export function stripXmlMarkup(xml: string) {
  return xml.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
}
