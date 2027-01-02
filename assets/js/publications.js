(() => {
  const form = document.querySelector('#pub-filters');
  const {query, year, journal, topic, authorship} = form.elements;
  // A paper can have both roles. Count it once, excluding manuscripts under review.
  const roleNames = {first: 'first author', corresponding: 'corresponding author', co: 'co-author'};
  const roleFilter = item => item.dataset.role === 'co' ? 'co' : 'lead';
  // Short labels keep the three filters legible on narrow phones.
  const compact = window.matchMedia('(max-width: 450px)');
  function labelFilters() {
    year.options[0].text = compact.matches ? 'Year' : 'All years';
    journal.options[0].text = compact.matches ? 'Journal' : 'All journals';
    topic.options[0].text = compact.matches ? 'Topic' : 'All topics';
    query.placeholder = compact.matches ? 'Search articles' : 'Search articles or authors';
  }
  labelFilters();
  compact.addEventListener('change', labelFilters);

  // Index the complete bylines before fitting them to the available width.
  const papers = [...document.querySelectorAll('#journal .cite')].map(item => ({
    item,
    year: item.querySelector('time')?.textContent || 'Under review',
    journal: item.querySelector('.jrnl')?.textContent,
    // Manuscripts under review list no topics.
    topics: item.querySelector('.topics')?.textContent.split(' · ') || [],
    text: [item.dataset.role.split(' ').map(role => roleNames[role]).join(' '), item.textContent,
      item.querySelector('a[href*="doi.org"]')?.href].join(' ').toLowerCase()
  }));

  // Each topic becomes a legend entry: a colour swatch (style.css) and a shortcut to its filter.
  for (const paper of papers) {
    paper.item.querySelector('.topics')?.replaceChildren(...paper.topics.map(name => {
      const entry = document.createElement('button');
      entry.type = 'button';
      entry.className = 'tp';
      entry.dataset.t = name.toLowerCase().replace(/\s+/g, '-');
      entry.textContent = name;
      entry.title = 'Show articles on ' + name.toLowerCase();
      entry.addEventListener('click', () => {
        topic.value = topic.value === name ? '' : name;
        update();
      });
      return entry;
    }));
  }

  const published = papers.filter(p => p.journal);
  document.querySelector('[data-count="published"]').textContent = published.length;
  document.querySelector('[data-count="lead"]').textContent = published.filter(p => roleFilter(p.item) === 'lead').length;
  document.querySelector('[data-count="talks"]').textContent = document.querySelectorAll('#presentations article').length;

  function fitByline(line) {
    const original = line.cloneNode(true);
    const names = line.textContent.split(', ');
    const me = line.querySelector('strong').textContent;
    const toggle = document.createElement('button');
    toggle.type = 'button';
    let expanded = false;
    let width = 0;

    function render() {
      line.replaceChildren(...original.cloneNode(true).childNodes);
      toggle.setAttribute('aria-expanded', String(expanded));
      if (expanded) {
        toggle.textContent = 'Show less';
        toggle.setAttribute('aria-label', 'Collapse author list');
        line.append(' ', toggle);
        return;
      }
      const wraps = () => line.scrollHeight > parseFloat(getComputedStyle(line).lineHeight) + 1;
      if (!wraps()) return;
      toggle.textContent = 'et al.';
      toggle.setAttribute('aria-label', 'Show all listed authors');
      // Keep the original order and mark any omissions before the highlighted name.
      for (let n = names.length - 1; n >= 0; n--) {
        const visible = names.slice(0, n);
        if (!visible.includes(me)) visible.push('…', me);
        line.replaceChildren();
        for (const name of visible) {
          line.append(name === me ? original.querySelector('strong').cloneNode(true) : name, ', ');
        }
        line.append(toggle);
        if (!wraps()) break;
      }
    }
    toggle.addEventListener('click', () => {
      expanded = !expanded;
      render();
      toggle.focus({preventScroll:true});
    });
    new ResizeObserver(() => {
      if (line.clientWidth && width !== line.clientWidth) {
        width = line.clientWidth;
        expanded = false;
        render();
      }
    }).observe(line);
  }
  if ('ResizeObserver' in window) document.querySelectorAll('.authors').forEach(fitByline);

  function options(select, values) {
    for (const value of new Set(values)) select.add(new Option(value, value));
  }
  options(year, papers.map(p => p.year).sort().reverse());
  options(journal, papers.map(p => p.journal).filter(Boolean).sort());
  options(topic, papers.flatMap(p => p.topics).sort());

  const list = document.querySelector('#journal .cites');
  const motion = window.matchMedia('(prefers-reduced-motion: no-preference)');
  let reveal;
  function update() {
    const words = query.value.trim().toLowerCase().split(/\s+/);
    let count = 0;
    let changed = false;
    for (const paper of papers) {
      const match = (!year.value || year.value === paper.year)
        && (!journal.value || journal.value === paper.journal)
        && (!topic.value || paper.topics.includes(topic.value))
        && (!authorship.value || authorship.value === roleFilter(paper.item))
        && words.every(word => paper.text.includes(word));
      if (paper.item.hidden === match) changed = true;
      paper.item.hidden = !match;
      if (match) count++;
    }
    // Skip animation while typing if the same papers still match.
    if (changed && list.animate && motion.matches) {
      reveal?.cancel();
      if (count) reveal = list.animate([
        {opacity: .65, transform: 'translateY(4px)'},
        {opacity: 1, transform: 'translateY(0)'}
      ], {duration: 175, easing: 'ease-out'});
    }
    for (const entry of list.querySelectorAll('.tp')) {
      entry.setAttribute('aria-pressed', String(entry.textContent === topic.value));
    }
    const active = !!(query.value || year.value || journal.value || topic.value || authorship.value);
    form.querySelector('button').disabled = !active;
    document.querySelector('.pub-empty').hidden = count > 0;
    document.querySelector('#pub-count').textContent = active
      ? count + ' of ' + papers.length + ' articles'
      : published.length + ' published · ' +
        papers.filter(p => !p.journal).length + ' under review';
  }
  form.addEventListener('input', update);
  form.addEventListener('submit', event => event.preventDefault());
  form.addEventListener('reset', () => requestAnimationFrame(update));
  form.hidden = false;
  update();
})();
