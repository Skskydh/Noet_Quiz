import React from 'react';

export function cleanDash(text: string): string {
  return text.replace(/ — /g, ', ').replace(/—/g, ', ').replace(/ – /g, ', ');
}

export function formatInline(text: string): React.ReactNode {
  const parts = cleanDash(text).split(/(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/g);
  return parts.map((part, pIdx) => {
    if (part.startsWith('**') && part.endsWith('**')) return <strong key={pIdx}>{part.slice(2, -2)}</strong>;
    if (part.startsWith('`') && part.endsWith('`')) {
      return (
        <code
          key={pIdx}
          style={{ background: '#f2ebff', color: '#5b21b6', padding: '1px 6px', borderRadius: 6, fontSize: '0.9em' }}
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    if (part.startsWith('*') && part.endsWith('*')) return <em key={pIdx}>{part.slice(1, -1)}</em>;
    return part;
  });
}

function parseTableCells(line: string): string[] {
  const trimmed = line.trim().replace(/^\|/, '').replace(/\|$/, '');
  return trimmed.split('|').map((c) => c.trim());
}

function isTableSeparatorRow(line: string): boolean {
  const t = line.trim();
  return t.includes('|') && /^\|?[\s:\-|]+\|?$/.test(t) && t.includes('-');
}

export function formatRichText(text: string): React.ReactNode {
  const lines = cleanDash(text).split('\n');
  const blocks: React.ReactNode[] = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];
    const nextLine = i + 1 < lines.length ? lines[i + 1] : '';

    // Parse GitHub-style Markdown tables into crisp HTML <table>
    if (line.trim().includes('|') && isTableSeparatorRow(nextLine)) {
      const headers = parseTableCells(line);
      i += 2;
      const bodyRows: string[][] = [];
      while (i < lines.length && lines[i].trim().includes('|') && lines[i].trim() !== '') {
        if (!isTableSeparatorRow(lines[i])) {
          bodyRows.push(parseTableCells(lines[i]));
        }
        i += 1;
      }
      blocks.push(
        <div key={`tbl-${i}`} className="chat-md-table-wrap">
          <table className="chat-md-table">
            <thead>
              <tr>
                {headers.map((h, hIdx) => (
                  <th key={hIdx}>{formatInline(h || ' ')}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {bodyRows.map((row, rIdx) => (
                <tr key={rIdx}>
                  {headers.map((_, cIdx) => (
                    <td key={cIdx}>{formatInline(row[cIdx] ?? '')}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
      continue;
    }

    const isBullet = line.trim().startsWith('- ') || line.trim().startsWith('• ');
    const cleanLine = isBullet ? line.trim().slice(2) : line;
    const rendered = formatInline(cleanLine);
    if (isBullet) {
      blocks.push(
        <div key={`b-${i}`} style={{ paddingLeft: 14, position: 'relative', margin: '3px 0' }}>
          <span style={{ position: 'absolute', left: 2, color: 'var(--violet)' }}>•</span>
          {rendered}
        </div>
      );
    } else {
      blocks.push(
        <div key={`l-${i}`} style={{ minHeight: line.trim() === '' ? 8 : undefined, margin: '2px 0' }}>
          {rendered}
        </div>
      );
    }
    i += 1;
  }

  return blocks;
}
