package io.metersphere.plugin.jira.util;

import org.apache.commons.lang3.StringUtils;

import java.util.ArrayList;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Converts Jira wiki markup (and common Markdown-like text produced by Jira)
 * into the HTML expected by MeterSphere rich-text fields.
 */
public final class JiraWikiRenderer {

    private static final Pattern HEADING = Pattern.compile("^h([1-6])\\.\\s*(.*)$");
    private static final Pattern JIRA_LIST = Pattern.compile("^([*#]+)\\s+(.*)$");
    private static final Pattern MD_LIST = Pattern.compile("^(\\s*)([-*+]|\\d+[.)])\\s+(.*)$");
    private static final Pattern TABLE_ROW = Pattern.compile("^\\s*\\|(.+)\\|\\s*$");
    private static final Pattern JIRA_LINK = Pattern.compile("\\[([^\\]|]+)(?:\\|([^\\]]+))?]");
    private static final Pattern INLINE_CODE = Pattern.compile("\\{\\{([^{}]+)}}|`([^`\\n]+)`");
    private static final Pattern BARE_URL = Pattern.compile("(https?://[^\\s<>()]+)");
    private static final Pattern COLOR = Pattern.compile("\\{color:([#a-zA-Z0-9(),.\\s]+)}(.*?)\\{color}", Pattern.DOTALL);
    private static final Pattern MACRO_LINE = Pattern.compile("^\\{(panel|info|note|warning|tip|quote|expand)(?::([^}]*))?}$");
    private static final Pattern MACRO_END = Pattern.compile("^\\{(panel|info|note|warning|tip|quote|expand)}$");

    private JiraWikiRenderer() {
    }

    public static String render(String content) {
        if (StringUtils.isBlank(content)) {
            return content;
        }
        String normalized = content.replace("\r\n", "\n").replace('\r', '\n');
        String[] lines = normalized.split("\n", -1);
        StringBuilder html = new StringBuilder(normalized.length() * 2);
        List<String> paragraph = new ArrayList<>();
        List<String> tableRows = new ArrayList<>();
        List<String> listLevels = new ArrayList<>();
        boolean inCode = false;
        boolean noFormatBlock = false;
        String codeLanguage = "";
        StringBuilder code = new StringBuilder();

        for (String rawLine : lines) {
            String line = rawLine.stripTrailing();

            if (inCode) {
                boolean closes = noFormatBlock ? line.equals("{noformat}")
                        : (line.matches("^\\{code(?::[^}]*)?}$") || line.startsWith("```"));
                if (closes) {
                    html.append("<pre><code");
                    if (StringUtils.isNotBlank(codeLanguage)) {
                        html.append(" class=\"language-").append(escapeAttr(codeLanguage)).append("\"");
                    }
                    html.append(">").append(escapeHtml(code.toString())).append("</code></pre>");
                    code.setLength(0);
                    codeLanguage = "";
                    inCode = false;
                    noFormatBlock = false;
                } else {
                    code.append(rawLine).append('\n');
                }
                continue;
            }

            if (line.matches("^\\{code(?::[^}]*)?}$")) {
                flushParagraph(html, paragraph);
                flushTable(html, tableRows);
                flushLists(html, listLevels);
                String inner = line.length() > 6 ? line.substring(6, Math.max(6, line.length() - 1)) : "";
                codeLanguage = inner.startsWith(":") ? inner.substring(1).split("\\|", 2)[0].trim() : "";
                inCode = true;
                continue;
            }
            if (line.startsWith("```")) {
                flushParagraph(html, paragraph);
                flushTable(html, tableRows);
                flushLists(html, listLevels);
                codeLanguage = line.substring(3).trim();
                inCode = true;
                continue;
            }

            // Jira {noformat} blocks are preformatted text without syntax highlighting.
            if (line.equals("{noformat}")) {
                flushParagraph(html, paragraph);
                flushTable(html, tableRows);
                flushLists(html, listLevels);
                codeLanguage = "";
                inCode = true;
                noFormatBlock = true;
                continue;
            }

            Matcher heading = HEADING.matcher(line);
            if (heading.matches()) {
                flushParagraph(html, paragraph);
                flushTable(html, tableRows);
                flushLists(html, listLevels);
                int level = Integer.parseInt(heading.group(1));
                html.append("<h").append(level).append(">")
                        .append(renderInline(heading.group(2)))
                        .append("</h").append(level).append(">");
                continue;
            }

            if (line.matches("^-{4,}$")) {
                flushParagraph(html, paragraph);
                flushTable(html, tableRows);
                flushLists(html, listLevels);
                html.append("<hr/>");
                continue;
            }

            if (line.startsWith("bq.")) {
                flushParagraph(html, paragraph);
                flushTable(html, tableRows);
                flushLists(html, listLevels);
                String quoteText = line.length() > 3 ? line.substring(3).trim() : "";
                html.append("<blockquote><p>").append(renderInline(quoteText)).append("</p></blockquote>");
                continue;
            }

            Matcher macro = MACRO_LINE.matcher(line);
            if (macro.matches()) {
                flushParagraph(html, paragraph);
                flushTable(html, tableRows);
                flushLists(html, listLevels);
                html.append("<div class=\"jira-macro jira-").append(macro.group(1)).append("\">");
                continue;
            }
            if (MACRO_END.matcher(line).matches()) {
                flushParagraph(html, paragraph);
                flushTable(html, tableRows);
                flushLists(html, listLevels);
                html.append("</div>");
                continue;
            }

            Matcher table = TABLE_ROW.matcher(line);
            if (table.matches() && line.contains("|")) {
                flushParagraph(html, paragraph);
                flushLists(html, listLevels);
                tableRows.add(line);
                continue;
            } else {
                flushTable(html, tableRows);
            }

            if (StringUtils.isBlank(line)) {
                flushParagraph(html, paragraph);
                flushLists(html, listLevels);
                continue;
            }

            if (isListItem(line)) {
                flushParagraph(html, paragraph);
                renderListItem(html, line, listLevels);
                continue;
            }
            flushLists(html, listLevels);

            paragraph.add(line);
        }

        if (inCode) {
            html.append("<pre><code>").append(escapeHtml(code.toString())).append("</code></pre>");
        }
        flushParagraph(html, paragraph);
        flushTable(html, tableRows);
        flushLists(html, listLevels);
        return html.toString();
    }

    private static boolean isListItem(String line) {
        return JIRA_LIST.matcher(line).matches() || MD_LIST.matcher(line).matches();
    }

    private static void renderListItem(StringBuilder html, String line, List<String> openLists) {
        String levelKey;
        boolean ordered;
        String text;
        Matcher jira = JIRA_LIST.matcher(line);
        if (jira.matches()) {
            String markers = jira.group(1);
            // Jira marker depth is the number of marker characters, and the last marker determines the type.
            levelKey = String.valueOf(markers.length());
            ordered = markers.charAt(markers.length() - 1) == '#';
            text = jira.group(2);
        } else {
            Matcher md = MD_LIST.matcher(line);
            if (!md.matches()) {
                StringBuilder paragraph = new StringBuilder(renderInline(line));
                html.append("<p>").append(paragraph).append("</p>");
                return;
            }
            String indent = md.group(1).replace("\t", "    ");
            levelKey = String.valueOf(indent.length() / 2 + 1);
            ordered = Character.isDigit(md.group(2).charAt(0));
            text = md.group(3);
        }

        int desiredDepth;
        try {
            desiredDepth = Math.max(1, Integer.parseInt(levelKey));
        } catch (NumberFormatException e) {
            desiredDepth = 1;
        }

        while (openLists.size() > desiredDepth) {
            html.append("</li></").append(openLists.remove(openLists.size() - 1)).append(">");
        }
        if (openLists.size() == desiredDepth) {
            html.append("</li><li>");
        }
        while (openLists.size() < desiredDepth) {
            String tag = openLists.size() + 1 == desiredDepth && ordered ? "ol" : "ul";
            openLists.add(tag);
            html.append("<").append(tag).append("><li>");
        }
        html.append(renderInline(text));
    }

    private static void flushLists(StringBuilder html, List<String> openLists) {
        while (!openLists.isEmpty()) {
            html.append("</li></").append(openLists.remove(openLists.size() - 1)).append(">");
        }
    }

    private static void flushParagraph(StringBuilder html, List<String> paragraph) {
        if (paragraph.isEmpty()) {
            return;
        }
        html.append("<p>");
        for (int i = 0; i < paragraph.size(); i++) {
            if (i > 0) {
                html.append("<br/>");
            }
            html.append(renderInline(paragraph.get(i)));
        }
        html.append("</p>");
        paragraph.clear();
    }

    private static void flushTable(StringBuilder html, List<String> rows) {
        if (rows.isEmpty()) {
            return;
        }
        html.append("<table><tbody>");
        for (String row : rows) {
            Matcher m = TABLE_ROW.matcher(row);
            if (!m.matches()) {
                continue;
            }
            String inner = m.group(1);
            String[] cells = inner.split("\\|\\|", -1);
            boolean header = inner.startsWith("||") || inner.endsWith("||");
            // If cells are separated by "||", split() leaves empty edge items; strip empties.
            html.append("<tr>");
            for (String cell : cells) {
                String value = cell.trim();
                if (value.isEmpty()) {
                    continue;
                }
                String tag = header ? "th" : "td";
                html.append("<").append(tag).append(">").append(renderInline(value)).append("</").append(tag).append(">");
            }
            html.append("</tr>");
        }
        html.append("</tbody></table>");
        rows.clear();
    }

    private static String renderInline(String text) {
        if (text == null) {
            return "";
        }
        // Protect inline code and links while other inline formatting is applied.
        List<String> placeholders = new ArrayList<>();
        String protectedText = text;

        Matcher codeMatcher = INLINE_CODE.matcher(protectedText);
        StringBuffer sb = new StringBuffer();
        while (codeMatcher.find()) {
            String code = codeMatcher.group(1) != null ? codeMatcher.group(1) : codeMatcher.group(2);
            String placeholder = placeholder(placeholders, "<code>" + escapeHtml(code) + "</code>");
            codeMatcher.appendReplacement(sb, Matcher.quoteReplacement(placeholder));
        }
        codeMatcher.appendTail(sb);
        protectedText = sb.toString();

        // Jira links [label|url], [url], [~accountId]
        Matcher linkMatcher = JIRA_LINK.matcher(protectedText);
        sb = new StringBuffer();
        while (linkMatcher.find()) {
            String label = linkMatcher.group(1).trim();
            String target = linkMatcher.group(2) == null ? label : linkMatcher.group(2).trim();
            String rendered;
            if (label.startsWith("~")) {
                rendered = "<span class=\"jira-mention\">@" + escapeHtml(label.substring(1)) + "</span>";
            } else if (target.startsWith("http://") || target.startsWith("https://") || target.startsWith("mailto:")) {
                String href = target.split("\\|", 2)[0].trim();
                rendered = "<a href=\"" + escapeAttr(href) + "\" target=\"_blank\" rel=\"noopener noreferrer\">"
                        + escapeHtml(label) + "</a>";
            } else {
                rendered = escapeHtml(label);
            }
            linkMatcher.appendReplacement(sb, Matcher.quoteReplacement(placeholder(placeholders, rendered)));
        }
        linkMatcher.appendTail(sb);
        protectedText = sb.toString();

        // Escape remaining raw HTML markup.
        protectedText = escapeHtml(protectedText);

        // Bare URLs (already protected placeholders are not matched).
        Matcher urlMatcher = BARE_URL.matcher(protectedText);
        sb = new StringBuffer();
        while (urlMatcher.find()) {
            String url = urlMatcher.group(1);
            String html = "<a href=\"" + escapeAttr(url) + "\" target=\"_blank\" rel=\"noopener noreferrer\">"
                    + url + "</a>";
            urlMatcher.appendReplacement(sb, Matcher.quoteReplacement(placeholder(placeholders, html)));
        }
        urlMatcher.appendTail(sb);
        protectedText = sb.toString();

        // Jira color macro {color:red}...{color}.
        Matcher colorMatcher = COLOR.matcher(protectedText);
        sb = new StringBuffer();
        while (colorMatcher.find()) {
            String color = colorMatcher.group(1).trim();
            if (color.matches("^[#a-zA-Z0-9(),.%\\s]+$")) {
                String html = "<span style=\"color:" + escapeAttr(color) + "\">" + colorMatcher.group(2) + "</span>";
                colorMatcher.appendReplacement(sb, Matcher.quoteReplacement(placeholder(placeholders, html)));
            } else {
                colorMatcher.appendReplacement(sb, Matcher.quoteReplacement(colorMatcher.group(2)));
            }
        }
        colorMatcher.appendTail(sb);
        protectedText = sb.toString();

        // Bold / italic / underline / strikethrough / superscript / subscript.
        protectedText = protectedText.replaceAll("\\*\\*([^*\\n]+?)\\*\\*", "<strong>$1</strong>");
        protectedText = protectedText.replaceAll("(?<!\\w)\\*([^*\\n]+?)\\*(?!\\w)", "<strong>$1</strong>");
        protectedText = protectedText.replaceAll("(?<!\\w)__([^_\\n]+?)__(?!\\w)", "<strong>$1</strong>");
        protectedText = protectedText.replaceAll("(?<!\\w)_([^_\\n]+?)_(?!\\w)", "<em>$1</em>");
        protectedText = protectedText.replaceAll("(?<!\\w)\\?\\?([^?\\n]+?)\\?\\?(?!\\w)", "<cite>$1</cite>");
        protectedText = protectedText.replaceAll("(?<!\\w)\\^([^\\^\\n]+?)\\^(?!\\w)", "<sup>$1</sup>");
        protectedText = protectedText.replaceAll("(?<!\\w)~([^~\\n]+?)~(?!\\w)", "<sub>$1</sub>");
        protectedText = protectedText.replaceAll("(?<!\\w)\\+(?!\\s)([^+\\n]+?)(?<!\\s)\\+(?!\\w)", "<u>$1</u>");
        protectedText = protectedText.replaceAll("(?<!\\w)-(?!\\s)([^-\\n]+?)(?<!\\s)-(?!\\w)", "<del>$1</del>");

        for (int i = 0; i < placeholders.size(); i++) {
            protectedText = protectedText.replace(placeholderToken(i), placeholders.get(i));
        }
        return protectedText;
    }

    private static String placeholder(List<String> placeholders, String html) {
        placeholders.add(html);
        return placeholderToken(placeholders.size() - 1);
    }

    private static String placeholderToken(int index) {
        return "\u0000MS" + index + "\u0000";
    }

    private static String escapeHtml(String value) {
        if (value == null) {
            return "";
        }
        return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("\"", "&quot;");
    }

    private static String escapeAttr(String value) {
        return escapeHtml(value).replace("'", "&#39;");
    }
}
