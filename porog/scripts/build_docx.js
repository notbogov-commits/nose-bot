// Сборка сценария ПОРОГ в .docx из простой разметки.
// Разметка: "# " заголовок, "## " блок, "### " пункт айсберга,
// "> " пометка для монтажа, "! " служебный абзац (не читается), "---" разрыв страницы,
// остальное – текст для чтения вслух.
const fs = require('fs');
const { Document, Packer, Paragraph, TextRun, HeadingLevel, AlignmentType, PageBreak, Footer, PageNumber, BorderStyle } = require('docx');

const [,, src, out] = process.argv;
const lines = fs.readFileSync(src, 'utf8').split('\n');
const FONT = 'Times New Roman';
const kids = [];
for (const raw of lines) {
  const l = raw.trimEnd();
  if (!l.trim()) continue;
  if (l === '---') { kids.push(new Paragraph({ children: [new PageBreak()] })); continue; }
  if (l.startsWith('# ')) { kids.push(new Paragraph({ heading: HeadingLevel.TITLE, alignment: AlignmentType.CENTER, children: [new TextRun(l.slice(2))] })); continue; }
  if (l.startsWith('## ')) { kids.push(new Paragraph({ heading: HeadingLevel.HEADING_1, border: { bottom: { style: BorderStyle.SINGLE, size: 6, color: '999999', space: 4 } }, children: [new TextRun(l.slice(3))] })); continue; }
  if (l.startsWith('### ')) { kids.push(new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun(l.slice(4))] })); continue; }
  if (l.startsWith('> ')) { kids.push(new Paragraph({ spacing: { before: 0, after: 120, line: 276 }, indent: { left: 360 }, children: [new TextRun({ text: 'Монтаж: ', bold: true, italics: true, color: '7A7A7A', size: 24 }), new TextRun({ text: l.slice(2), italics: true, color: '7A7A7A', size: 24 })] })); continue; }
  if (l.startsWith('! ')) { kids.push(new Paragraph({ spacing: { after: 120, line: 300 }, children: [new TextRun({ text: l.slice(2), size: 26, color: '333333' })] })); continue; }
  kids.push(new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { after: 160, line: 360 }, children: [new TextRun(l)] }));
}
const doc = new Document({
  styles: {
    default: { document: { run: { font: FONT, size: 28 } } },
    paragraphStyles: [
      { id: 'Title', name: 'Title', basedOn: 'Normal', run: { font: FONT, size: 40, bold: true }, paragraph: { spacing: { before: 0, after: 240 }, keepNext: true } },
      { id: 'Heading1', name: 'Heading 1', basedOn: 'Normal', next: 'Normal', run: { font: FONT, size: 32, bold: true }, paragraph: { spacing: { before: 360, after: 160 }, keepNext: true, outlineLevel: 0 } },
      { id: 'Heading2', name: 'Heading 2', basedOn: 'Normal', next: 'Normal', run: { font: FONT, size: 28, bold: true, italics: true }, paragraph: { spacing: { before: 200, after: 80 }, keepNext: true, outlineLevel: 1 } },
    ],
  },
  sections: [{
    properties: { page: { margin: { top: 1134, bottom: 1134, left: 1418, right: 850 } } },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ children: [PageNumber.CURRENT], size: 20, color: '888888' })] })] }) },
    children: kids,
  }],
});
Packer.toBuffer(doc).then(b => fs.writeFileSync(out, b));
