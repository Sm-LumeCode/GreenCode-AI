function renderList(items) {
    // --- INEFFICIENT BLOCK START ---
    for (let i = 0; i < items.length; i++) {
        document.getElementById('list').innerHTML += '<li>' + items[i] + '</li>';
    }
    // --- INEFFICIENT BLOCK END ---
}

function computeStats(items) {
    // --- INEFFICIENT BLOCK START ---
    let total = 0;
    items.forEach(item => {
        total += computeExpensive(item);
    });
    // --- INEFFICIENT BLOCK END ---
    return total;
}

function computeExpensive(val) {
    let result = 0;
    for(let i=0; i<1000; i++) {
        result += Math.sqrt(val * i);
    }
    return result;
}

// Dummy execution
const data = [1, 2, 3, 4, 5];
// renderList(data); // Un-comment in browser
console.log(computeStats(data));
