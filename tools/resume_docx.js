#!/usr/bin/env node
// Build an ATS-friendly resume .docx from a JSON file.
//   node tools/resume_docx.js resume/src/master_ai.json resume/master_ai.docx
// JSON shape (all text is plain; no personal data lives in this repo):
// { "name": "", "headline": "", "contact": [{"text": "", "url": ""}],
//   "sections": [
//     {"title": "PROFESSIONAL SUMMARY", "type": "text", "text": ""},
//     {"title": "TECHNICAL SKILLS", "type": "skills", "rows": [["Label", "items"]]},
//     {"title": "PROFESSIONAL EXPERIENCE", "type": "jobs", "items": [{"title": "", "org": "", "location": "", "dates": "", "tech": "", "bullets": [""]}]},
//     {"title": "PROJECTS", "type": "projects", "items": [{"name": "", "sub": "", "url": "", "tech": "", "bullets": [""]}]},
//     {"title": "EDUCATION", "type": "education", "items": [{"degree": "", "school": "", "dates": "", "note": ""}]} ] }
const fs = require("fs");
const {
  Document, Packer, Paragraph, TextRun, ExternalHyperlink, AlignmentType, TabStopType, BorderStyle, LevelFormat,
} = require("docx");

const [, , src, out] = process.argv;
if (!src || !out) {
  console.error("usage: node tools/resume_docx.js <resume.json> <out.docx>");
  process.exit(2);
}
const r = JSON.parse(fs.readFileSync(src, "utf8"));
const FONT = r.font || "Arial";
const BODY = r.body_size || 20; // half-points: 20 = 10 pt
const MARGIN = r.margin || 720; // DXA: 720 = 0.5 in
const WIDTH = 12240 - 2 * MARGIN;
const RIGHT = [{ type: TabStopType.RIGHT, position: WIDTH }];

const run = (text, o = {}) => new TextRun({ text, font: FONT, size: o.size || BODY, bold: o.bold, italics: o.italics, color: o.color });
const link = (text, url, o = {}) =>
  url ? new ExternalHyperlink({ link: url, children: [new TextRun({ text, font: FONT, size: o.size || BODY, color: "1F4E79", underline: {} })] }) : run(text, o);
const para = (children, o = {}) =>
  new Paragraph({ children, alignment: o.align, tabStops: o.tabs, spacing: { before: o.before || 0, after: o.after || 0, line: o.line || 252 }, keepNext: o.keepNext, numbering: o.bullet ? { reference: "bullets", level: 0 } : undefined, border: o.border });

const kids = [];
kids.push(para([run(r.name, { bold: true, size: 32 })], { align: AlignmentType.CENTER, after: 20 }));
if (r.headline) kids.push(para([run(r.headline, { size: BODY + 2 })], { align: AlignmentType.CENTER, after: 20 }));
const contact = [];
(r.contact || []).forEach((c, i) => {
  if (i) contact.push(run("  |  "));
  contact.push(link(c.text, c.url));
});
kids.push(para(contact, { align: AlignmentType.CENTER, after: 60 }));

const heading = (t) =>
  para([run(t.toUpperCase(), { bold: true, size: BODY + 2, color: "1F4E79" })], {
    before: 140, after: 60, keepNext: true,
    border: { bottom: { style: BorderStyle.SINGLE, size: 6, color: "1F4E79", space: 1 } },
  });
const bullets = (list) => (list || []).forEach((b) => kids.push(para([run(b)], { bullet: true, after: 20 })));
const tech = (t) => t && kids.push(para([run("Tech: ", { bold: true, italics: true }), run(t, { italics: true })], { after: 20, keepNext: true }));

for (const s of r.sections) {
  kids.push(heading(s.title));
  if (s.type === "text") {
    kids.push(para([run(s.text)], { after: 20 }));
  } else if (s.type === "skills") {
    s.rows.forEach(([label, items]) => kids.push(para([run(label + ": ", { bold: true }), run(items)], { after: 20 })));
  } else if (s.type === "jobs") {
    s.items.forEach((j, i) => {
      kids.push(para([run(j.title, { bold: true }), run("  |  " + j.org), run("\t" + j.dates, { bold: true })], { tabs: RIGHT, before: i ? 80 : 0, keepNext: true }));
      if (j.location) kids.push(para([run(j.location, { italics: true })], { after: 20, keepNext: true }));
      tech(j.tech);
      bullets(j.bullets);
    });
  } else if (s.type === "projects") {
    s.items.forEach((p, i) => {
      const head = [run(p.name, { bold: true })];
      if (p.sub) head.push(run("  |  " + p.sub, { italics: true }));
      if (p.url) head.push(run("  |  "), link("GitHub", p.url));
      if (p.text) head.push(run(": " + p.text));
      kids.push(para(head, { before: i ? 60 : 0, keepNext: !!(p.bullets && p.bullets.length), after: p.text ? 20 : 0 }));
      tech(p.tech);
      bullets(p.bullets);
    });
  } else if (s.type === "education") {
    s.items.forEach((e) => {
      kids.push(para([run(e.degree, { bold: true }), run("\t" + e.dates, { bold: true })], { tabs: RIGHT, keepNext: true }));
      kids.push(para([run(e.school + (e.note ? "  |  " + e.note : ""))], { after: 40 }));
    });
  }
}

const doc = new Document({
  creator: r.name,
  title: r.name + " Resume",
  styles: { default: { document: { run: { font: FONT, size: BODY } } } },
  numbering: {
    config: [{
      reference: "bullets",
      levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 300, hanging: 200 } } } }],
    }],
  },
  sections: [{ properties: { page: { size: { width: 12240, height: 15840 }, margin: { top: MARGIN, bottom: MARGIN, left: MARGIN, right: MARGIN } } }, children: kids }],
});
Packer.toBuffer(doc).then((b) => {
  fs.writeFileSync(out, b);
  console.log("wrote " + out);
});
