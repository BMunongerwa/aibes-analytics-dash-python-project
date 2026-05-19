if (!window.dash_clientside) {
    window.dash_clientside = {};
}

window.dash_clientside.clientside = Object.assign(window.dash_clientside.clientside || {}, {
    printPage: function(n_clicks) {
        if (n_clicks) {
            window.print();
        }
        return '';
    }
});
