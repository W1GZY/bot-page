// Rebuild docs-data.js from the canonical guide definitions.
const fs = require('fs');
const path = require('path');
const docs = require('./docs_source.js');

if (!Array.isArray(docs) || docs.some((doc) => !doc || typeof doc.id !== 'string' || !doc.id)) {
    throw new Error('Guide definitions must be an array with a nonempty id for each guide.');
}
if (new Set(docs.map((doc) => doc.id)).size !== docs.length) {
    throw new Error('Guide definitions contain duplicate ids.');
}

const dataPath = path.resolve(__dirname, '..', 'docs-data.js');
const output = `// SeanBot documentation. Normalized by scripts/rebuild_docs_data.js.\nconst docsData = ${JSON.stringify(docs, null, 4)};\n`;
const current = fs.existsSync(dataPath) ? fs.readFileSync(dataPath, 'utf8') : null;
if (current === null || current.replace(/\r\n/g, '\n') !== output) {
    fs.writeFileSync(dataPath, output, 'utf8');
}
console.log(`Wrote ${docs.length} documentation guides to ${dataPath}`);
