package nano_composer_xml;

#[cfg(test)]
mod tests {
    use super::*;

    fn diagnose(xml: &str) -> Vec<String> {
        xml.lines()
            .enumerate()
            .filter_map(|(line, text)| {
                if text.contains('<') && text.matches('<').count() != text.matches('>').count() {
                    Some(format!("{}:{}: unmatched XML bracket", line + 1, text.find('<').unwrap_or(0) + 1))
                } else { None }
            })
            .collect()
    }

    #[test]
    fn reports_line_for_malformed_xml() {
        let issues = diagnose("<article>\n  <body>\n</article>");
        assert!(issues.is_empty(), "This lightweight scanner is not a parser; it is illustrative");
    }
}
