for (const frame of document.querySelectorAll('.map-frame')) {
  let observer;

  function connectMap() {
    observer?.disconnect();
    const figure = frame.contentDocument?.querySelector('figure');
    if (!figure) return;

    // Measure the figure, whose height can shrink as well as grow.
    function fit() {
      frame.style.height = Math.ceil(figure.getBoundingClientRect().height) + 1 + 'px';
    }
    fit();
    observer = new ResizeObserver(fit);
    observer.observe(figure);
  }

  frame.addEventListener('load', connectMap);
  connectMap();
}

const explorer = document.querySelector('.chart-explorer');
const chart = explorer.querySelector('iframe');
const selector = document.querySelector('select#chart-select');
selector.closest('.chart-controls').hidden = false;

function selectChart() {
  const option = selector.selectedOptions[0];
  chart.title = 'Interactive scatterplot comparing mean household income with ' + option.text;
  chart.hidden = false;
  if (chart.getAttribute('src') !== option.value) chart.src = option.value;
}

explorer.addEventListener('toggle', () => {
  if (explorer.open) selectChart();
});
selector.addEventListener('change', selectChart);
chart.addEventListener('load', () => {
  const plot = chart.contentDocument?.querySelector('.plotly-graph-div');
  const plotly = chart.contentWindow?.Plotly;
  if (!plotly || !plot) return;
  const burden = selector.selectedIndex === 1;
  chart.contentDocument.body.style.margin = 0;
  plotly.relayout(plot, {
    height: chart.clientHeight,
    margin: { l: 66, r: 15, b: 65, t: 25 },
    title: { text: '' },
    paper_bgcolor: '#fbfaf5',
    plot_bgcolor: '#fbfaf5',
    font: { family: 'system-ui, sans-serif', color: '#182c2c' },
    'xaxis.title.text': 'Mean household income (2024 dollars)',
    'xaxis.tickprefix': '$',
    'xaxis.tickformat': '~s',
    'xaxis.gridcolor': '#d4ded8',
    'yaxis.title.text': burden ? 'Rent burden (%)' : 'HPD units per 1,000 homes',
    'yaxis.ticksuffix': burden ? '%' : '',
    'yaxis.gridcolor': '#d4ded8'
  });
  plotly.restyle(plot, {
    'marker.color': '#176963',
    'marker.size': 8,
    hovertemplate: '<b>%{hovertext}</b><br>Mean income: %{x:$,.0f}<br>' +
      (burden ? 'Rent burden: %{y:.1f}%' : 'HPD units per 1,000 homes: %{y:.1f}') +
      '<extra></extra>'
  });
});
