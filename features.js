const categoryPills = Array.from(document.querySelectorAll('#featuresCategoryFilters .pill-btn'));
const moduleSearch = document.getElementById('moduleSearch');
const moduleCards = Array.from(document.querySelectorAll('.feature-cat-card'));
const moduleResultsSummary = document.getElementById('moduleResultsSummary');
const moduleEmptyState = document.getElementById('moduleEmptyState');
const moduleSections = Array.from(document.querySelectorAll('.feature-cat'));
let activeModuleCategory = 'all';

function applyModuleFilters() {
    const query = moduleSearch?.value.trim().toLowerCase() || '';
    let visibleCount = 0;

    moduleCards.forEach(card => {
        const categoryMatches = activeModuleCategory === 'all' || card.dataset.category === activeModuleCategory;
        // Visible copy is authoritative; data-search only adds keywords the card does not spell out.
        const haystack = `${card.textContent} ${card.dataset.search || ''}`.toLowerCase();
        const searchMatches = !query || haystack.includes(query);
        const visible = categoryMatches && searchMatches;
        card.hidden = !visible;
        if (visible) visibleCount += 1;
    });

    moduleSections.forEach(section => {
        section.hidden = !section.querySelector('.feature-cat-card:not([hidden])');
    });

    if (moduleResultsSummary) {
        moduleResultsSummary.textContent = `${visibleCount} module${visibleCount === 1 ? '' : 's'}`;
    }
    if (moduleEmptyState) moduleEmptyState.hidden = visibleCount !== 0;
}

function setModuleCategory(category) {
    activeModuleCategory = category || 'all';
    categoryPills.forEach(pill => {
        pill.classList.toggle('active', (pill.dataset.category || 'all') === activeModuleCategory);
    });
    applyModuleFilters();
}

categoryPills.forEach(pill => {
    pill.addEventListener('click', () => setModuleCategory(pill.dataset.category));
});

moduleSearch?.addEventListener('input', applyModuleFilters);

// A link from the homepage names a card such as #feature-tickets. Clear any
// filter that would hide it, then bring it under the sticky header.
function showFeatureFromHash() {
    const raw = window.location.hash.slice(1);
    if (!raw) return;
    let target;
    try {
        target = document.getElementById(decodeURIComponent(raw));
    } catch {
        target = document.getElementById(raw);
    }
    if (!target?.classList.contains('feature-cat-card')) return;

    if (activeModuleCategory !== 'all' || moduleSearch?.value) {
        if (moduleSearch) moduleSearch.value = '';
        setModuleCategory('all');
    }
    requestAnimationFrame(() => target.scrollIntoView({ block: 'start' }));
}

window.addEventListener('hashchange', showFeatureFromHash);

applyModuleFilters();
showFeatureFromHash();
