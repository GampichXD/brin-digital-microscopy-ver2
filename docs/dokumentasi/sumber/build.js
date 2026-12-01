// Render doc.json -> Dokumentasi_Teknis_Mikroskop_Digital.docx (docx-js)
const fs = require('fs');
const path = require('path');
const {
  Document, Packer, Paragraph, TextRun, HeadingLevel, AlignmentType, Table, TableRow, TableCell,
  WidthType, ShadingType, BorderStyle, ImageRun, PageBreak, TableOfContents, Footer, Header,
  PageNumber, LevelFormat, TabStopType, LineRuleType,
} = require('docx');

const blocks = JSON.parse(fs.readFileSync(path.join(__dirname, 'doc.json'), 'utf8'));
const OUT = process.argv[2] || path.join(__dirname, 'Dokumentasi_Teknis_Mikroskop_Digital.docx');
const FONT = 'Arial';
const MONO = 'Consolas';
const CONTENT_W = 9638; // A4 (11906) - 2 x 1134 margin

// **tebal** dan `kode` di dalam teks
function runs(text, opts = {}) {
  const out = [];
  const re = /(\*\*[^*]+\*\*|`[^`]+`)/g;
  let last = 0, m;
  while ((m = re.exec(text)) !== null) {
    if (m.index > last) out.push(new TextRun({ text: text.slice(last, m.index), ...opts }));
    const tok = m[0];
    if (tok.startsWith('**')) out.push(new TextRun({ text: tok.slice(2, -2), bold: true, ...opts }));
    else out.push(new TextRun({ text: tok.slice(1, -1), font: MONO, size: opts.size ? opts.size - 2 : 19, ...opts, font: MONO }));
    last = m.index + tok.length;
  }
  if (last < text.length) out.push(new TextRun({ text: text.slice(last), ...opts }));
  return out;
}

function pngSize(file) {
  const b = fs.readFileSync(file);
  return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) };
}

const border = { style: BorderStyle.SINGLE, size: 4, color: 'BFBFBF' };
const borders = { top: border, bottom: border, left: border, right: border };

function table(b) {
  const n = b.cols.length;
  let widths = b.widths && b.widths.length === n ? b.widths.slice() : Array(n).fill(Math.floor(CONTENT_W / n));
  const sum = widths.reduce((a, c) => a + c, 0);
  widths = widths.map(w => Math.floor(w * CONTENT_W / sum));
  widths[n - 1] += CONTENT_W - widths.reduce((a, c) => a + c, 0);
  const size = b.small ? 16 : 19;
  const cell = (text, i, head, shade) => new TableCell({
    borders, width: { size: widths[i], type: WidthType.DXA },
    shading: head ? { fill: '1F3864', type: ShadingType.CLEAR, color: 'auto' } : (shade ? { fill: 'F2F6FB', type: ShadingType.CLEAR, color: 'auto' } : undefined),
    margins: { top: 50, bottom: 50, left: 90, right: 90 },
    children: [new Paragraph({ spacing: { before: 0, after: 0 }, children: head
      ? [new TextRun({ text: String(text), bold: true, color: 'FFFFFF', size, font: FONT })]
      : runs(String(text), { size, font: FONT }) })],
  });
  const rows = [new TableRow({ tableHeader: true, children: b.cols.map((c, i) => cell(c, i, true)) })];
  b.rows.forEach((r, ri) => rows.push(new TableRow({ cantSplit: true, children: r.map((c, i) => cell(c, i, false, ri % 2 === 1)) })));
  return [new Table({ width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: widths, rows }),
          new Paragraph({ spacing: { before: 0, after: 120 }, children: [] })];
}

let numInstance = 0;
const children = [];

// ── Sampul ──
children.push(
  new Paragraph({ spacing: { before: 2600, after: 200 }, alignment: AlignmentType.CENTER,
    children: [new TextRun({ text: 'DOKUMENTASI TEKNIS', bold: true, size: 30, color: '1F3864', font: FONT })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 200 },
    children: [new TextRun({ text: 'Sistem Mikroskop Digital Jarak Jauh', bold: true, size: 44, font: FONT })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 600 },
    children: [new TextRun({ text: 'Smart Digital Microscope berbasis Jetson Orin Nano, CNC GRBL, dan Web', size: 26, color: '444444', font: FONT })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, border: { top: { style: BorderStyle.SINGLE, size: 8, color: '1F3864', space: 8 } },
    spacing: { after: 120 }, children: [new TextRun({ text: 'Kode, perangkat keras, proses bisnis, rumus, referensi, dan tutorial pengujian', size: 22, font: FONT })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 120 },
    children: [new TextRun({ text: 'Tugas Akhir S1 Teknik Elektro - BRIN x Universitas Diponegoro', size: 22, font: FONT })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 120 },
    children: [new TextRun({ text: 'Versi build 2026-12-01-penonton-image-gathering  |  1 Desember 2026', size: 20, color: '666666', font: FONT })] }),
  new Paragraph({ children: [new PageBreak()] }),
  new Paragraph({ spacing: { after: 200 }, children: [new TextRun({ text: 'Daftar Isi', bold: true, size: 32, font: FONT })] }),
  new TableOfContents('Daftar Isi', { hyperlink: true, headingStyleRange: '1-2' }),
  new Paragraph({ spacing: { before: 120 }, children: [new TextRun({ text: 'Bila daftar isi kosong, klik kanan di atasnya lalu pilih Update Field (Word) atau Perbarui (LibreOffice).', italics: true, size: 18, color: '777777', font: FONT })] }),
);

let firstH1 = true;
for (const b of blocks) {
  switch (b.t) {
    case 'h1':
      children.push(new Paragraph({ heading: HeadingLevel.HEADING_1, pageBreakBefore: true, children: [new TextRun(b.text)] }));
      firstH1 = false;
      break;
    case 'h2': children.push(new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun(b.text)] })); break;
    case 'h3': children.push(new Paragraph({ heading: HeadingLevel.HEADING_3, children: [new TextRun(b.text)] })); break;
    case 'p': children.push(new Paragraph({ alignment: AlignmentType.JUSTIFIED, children: runs(b.text) })); break;
    case 'ref': children.push(new Paragraph({ indent: { left: 540, hanging: 540 }, spacing: { after: 80 }, children: runs(b.text, { size: 20 }) })); break;
    case 'note':
      children.push(new Paragraph({ shading: { fill: 'FFF8E1', type: ShadingType.CLEAR, color: 'auto' },
        border: { left: { style: BorderStyle.SINGLE, size: 18, color: 'F0A500', space: 6 } },
        indent: { left: 120 }, children: runs(b.text, { italics: true, size: 19 }) }));
      break;
    case 'bullets':
      b.items.forEach(it => children.push(new Paragraph({ numbering: { reference: 'bullets', level: 0 }, children: runs(it) })));
      break;
    case 'num': {
      numInstance += 1;
      b.items.forEach(it => children.push(new Paragraph({ numbering: { reference: 'numbers', level: 0, instance: numInstance }, children: runs(it) })));
      break;
    }
    case 'eq':
      children.push(new Paragraph({ alignment: AlignmentType.LEFT, indent: { left: 720 },
        tabStops: [{ type: TabStopType.RIGHT, position: CONTENT_W - 100 }],
        shading: { fill: 'F5F7FA', type: ShadingType.CLEAR, color: 'auto' }, spacing: { before: 60, after: 60 },
        children: [new TextRun({ text: b.text, font: 'Cambria Math', size: 23 }), ...(b.n ? [new TextRun({ text: '\t' + b.n, font: FONT, size: 20, color: '555555' })] : [])] }));
      break;
    case 'code':
      b.lines.forEach((ln, i) => children.push(new Paragraph({
        shading: { fill: 'F2F2F2', type: ShadingType.CLEAR, color: 'auto' }, indent: { left: 120, right: 120 },
        spacing: { before: i === 0 ? 80 : 0, after: i === b.lines.length - 1 ? 140 : 0, line: 250, lineRule: LineRuleType.AUTO },
        children: [new TextRun({ text: ln || ' ', font: MONO, size: 17 })] })));
      break;
    case 'img': {
      const s = pngSize(b.path);
      const w = Math.min(b.w, 640);
      const h = Math.round(w * s.h / s.w);
      children.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 120, after: 60, line: 240, lineRule: LineRuleType.AUTO }, keepNext: true,
        children: [new ImageRun({ type: 'png', data: fs.readFileSync(b.path), transformation: { width: w, height: h },
          altText: { title: b.cap || 'diagram', description: b.cap || 'diagram', name: path.basename(b.path) } })] }));
      if (b.cap) children.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 200 },
        children: [new TextRun({ text: b.cap, italics: true, size: 18, color: '555555' })] }));
      break;
    }
    case 'table': children.push(...table(b)); break;
    case 'pb': children.push(new Paragraph({ children: [new PageBreak()] })); break;
  }
}

const doc = new Document({
  creator: 'Dokumentasi Tugas Akhir',
  title: 'Dokumentasi Teknis Sistem Mikroskop Digital Jarak Jauh',
  features: { updateFields: true },
  styles: {
    default: { document: { run: { font: FONT, size: 21 }, paragraph: { spacing: { after: 110, line: 276, lineRule: LineRuleType.AUTO } } } },
    paragraphStyles: [
      { id: 'Heading1', name: 'Heading 1', basedOn: 'Normal', next: 'Normal', quickFormat: true,
        run: { size: 32, bold: true, font: FONT, color: '1F3864' }, paragraph: { spacing: { before: 120, after: 200 }, keepNext: true, outlineLevel: 0 } },
      { id: 'Heading2', name: 'Heading 2', basedOn: 'Normal', next: 'Normal', quickFormat: true,
        run: { size: 25, bold: true, font: FONT, color: '2E5597' }, paragraph: { spacing: { before: 240, after: 100 }, keepNext: true, outlineLevel: 1 } },
      { id: 'Heading3', name: 'Heading 3', basedOn: 'Normal', next: 'Normal', quickFormat: true,
        run: { size: 22, bold: true, font: FONT }, paragraph: { spacing: { before: 160, after: 80 }, keepNext: true, outlineLevel: 2 } },
    ],
  },
  numbering: { config: [
    { reference: 'bullets', levels: [{ level: 0, format: LevelFormat.BULLET, text: '•', alignment: AlignmentType.LEFT,
      style: { paragraph: { indent: { left: 540, hanging: 300 } } } }] },
    { reference: 'numbers', levels: [{ level: 0, format: LevelFormat.DECIMAL, text: '%1.', alignment: AlignmentType.LEFT,
      style: { paragraph: { indent: { left: 540, hanging: 360 } } } }] },
  ] },
  sections: [{
    properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1134, bottom: 1134, left: 1134, right: 1134 } } },
    headers: { default: new Header({ children: [new Paragraph({ alignment: AlignmentType.RIGHT,
      children: [new TextRun({ text: 'Dokumentasi Teknis - Sistem Mikroskop Digital Jarak Jauh', size: 16, color: '888888' })] })] }) },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER,
      children: [new TextRun({ children: ['Halaman ', PageNumber.CURRENT, ' dari ', PageNumber.TOTAL_PAGES], size: 16, color: '888888' })] })] }) },
    children,
  }],
});

Packer.toBuffer(doc).then(buf => { fs.writeFileSync(OUT, buf); console.log('ok', OUT, buf.length); });
