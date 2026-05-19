// Ensure Plotly charts resize when the window size changes (mobile/desktop)
window.addEventListener('load', function() {
    setTimeout(function() {
        if (window.Plotly && typeof window.Plotly.Plots.resize === 'function') {
            var graphs = document.getElementsByClassName('js-plotly-plot');
            for (var i = 0; i < graphs.length; i++) {
                try { window.Plotly.Plots.resize(graphs[i]); } catch (e) { }
            }
        }
    }, 500);
});

window.addEventListener('resize', function() {
    if (window.Plotly && typeof window.Plotly.Plots.resize === 'function') {
        var graphs = document.getElementsByClassName('js-plotly-plot');
        for (var i = 0; i < graphs.length; i++) {
            try { window.Plotly.Plots.resize(graphs[i]); } catch (e) { }
        }
    }
});
