// Every doc id in docs-data.js needs a categoryMap entry in index.js, and the
// other way round. An unmapped doc silently lands in the "Utilities & Automation"
// sidebar bucket; a renamed or removed doc leaves a stale entry behind.
//
// Run: node scripts/check_docs_map.js   (exit 0 = pass, exit 1 = fail)
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const root = path.resolve(__dirname, '..');

// Load docs-data.js in a sandbox the same way rebuild_docs_data.js does.
const context = {};
vm.createContext(context);
vm.runInContext(
    `${fs.readFileSync(path.join(root, 'docs-data.js'), 'utf8')}\n;globalThis.__docs = docsData;`,
    context
);
const docs = context.__docs;

// Extract the categoryMap block from index.js. The map is the source of
// truth for sidebar grouping; ids must match doc ids exactly.
const indexSource = fs.readFileSync(path.join(root, 'index.js'), 'utf8');
const mapMatch = indexSource.match(/const categoryMap = \{([\s\S]*?)\n        \};/);
if (!mapMatch) {
    console.error('::error::Could not locate "const categoryMap = { ... }" in index.js');
    process.exit(1);
}
const mappedIds = new Set(
    [...mapMatch[1].matchAll(/'([a-z0-9_]+)':\s*\{/g)].map((m) => m[1])
);

const docIds = docs.map((doc) => doc.id);
const unmapped = docIds.filter((id) => !mappedIds.has(id));
const stale = [...mappedIds].filter((id) => !docIds.includes(id));

let failed = false;
if (unmapped.length) {
    failed = true;
    console.error(
        `::error::${unmapped.length} doc id(s) missing from categoryMap in index.js ` +
        `(they silently fall into the default "utility" sidebar group): ` +
        unmapped.join(', ')
    );
}
if (stale.length) {
    failed = true;
    console.error(
        `::error::${stale.length} stale categoryMap entr(ies) in index.js point at ` +
        `doc ids that no longer exist in docs-data.js: ` +
        stale.join(', ')
    );
}

// Duplicate doc ids would render two identical articles/links.
const duplicates = docIds.filter((id, i) => docIds.indexOf(id) !== i);
if (duplicates.length) {
    failed = true;
    console.error(`::error::Duplicate doc ids in docs-data.js: ${[...new Set(duplicates)].join(', ')}`);
}

// Match card titles within guide titles to allow guides that cover multiple cards.
function decodeEntities(text) {
    return text
        .replace(/&amp;/g, '&')
        .replace(/&quot;/g, '"')
        .replace(/&#39;/g, "'")
        .replace(/&lt;/g, '<')
        .replace(/&gt;/g, '>');
}

const titlesById = new Map(docs.map((doc) => [doc.id, doc.title]));
const featuresSource = fs.readFileSync(path.join(root, 'features.html'), 'utf8');
const cards = [...featuresSource.matchAll(
    /<a class="feature-card feature-cat-card" href="docs\.html#([a-z0-9_]+)">([\s\S]*?)<\/a>/g
)];
const cardMismatches = [];
for (const [, id, body] of cards) {
    const titleMatch = body.match(/<h3 class="feature-title">([\s\S]*?)<\/h3>/);
    if (!titleMatch) {
        cardMismatches.push(`${id} (card has no title)`);
        continue;
    }
    const cardTitle = decodeEntities(titleMatch[1]).trim();
    const guideTitle = titlesById.get(id);
    if (!guideTitle) {
        cardMismatches.push(`${cardTitle} -> #${id} (no such guide)`);
    } else if (!guideTitle.includes(cardTitle)) {
        cardMismatches.push(`${cardTitle} -> ${guideTitle}`);
    }
}
if (!cards.length) {
    failed = true;
    console.error('::error::No feature cards found in features.html');
}
if (cardMismatches.length) {
    failed = true;
    console.error(
        `::error::${cardMismatches.length} feature card(s) open a guide whose title does not name them:\n  ` +
        cardMismatches.join('\n  ')
    );
}

if (failed) process.exit(1);

console.log(
    `✅ docs map OK: ${docIds.length} docs, ${mappedIds.size} mapped, 0 unmapped, 0 stale, ` +
    `${cards.length} feature cards all named by their guides.`
);
