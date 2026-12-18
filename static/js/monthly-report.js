// Monthly Class Report - Dependent Dropdowns
document.addEventListener('DOMContentLoaded', function() {
    // Get form elements
    const shiftSelect = document.getElementById('shift');
    const levelSelect = document.getElementById('level');
    const streamSelect = document.getElementById('stream');
    
    // Get data from hidden elements
    const streamsDataElement = document.getElementById('streams-data');
    const levelsDataElement = document.getElementById('levels-data');
    const allLevelsDataElement = document.getElementById('all-levels-data');
    
    // Parse data safely
    let streamsByLevel = {};
    let levelsByShift = {};
    let allLevels = [];
    
    try {
        if (streamsDataElement && streamsDataElement.textContent.trim()) {
            streamsByLevel = JSON.parse(streamsDataElement.textContent);
        }
    } catch (e) {
        console.error('Error parsing streams data:', e);
    }
    
    try {
        if (levelsDataElement && levelsDataElement.textContent.trim()) {
            levelsByShift = JSON.parse(levelsDataElement.textContent);
        }
    } catch (e) {
        console.error('Error parsing levels by shift data:', e);
    }
    
    try {
        if (allLevelsDataElement && allLevelsDataElement.textContent.trim()) {
            allLevels = JSON.parse(allLevelsDataElement.textContent);
        }
    } catch (e) {
        console.error('Error parsing all levels data:', e);
    }
    
    console.log('Data loaded:', { streamsByLevel, levelsByShift, allLevels });
    
    // Update classes when level changes
    levelSelect.addEventListener('change', function() {
        const levelId = this.value;
        console.log('Level changed to:', levelId);
        console.log('Available streams for level:', streamsByLevel[levelId]);
        
        // Clear current options
        streamSelect.innerHTML = '<option value="">All Classes</option>';
        
        if (levelId && streamsByLevel[levelId]) {
            streamsByLevel[levelId].forEach(function(stream) {
                const option = document.createElement('option');
                option.value = stream.id;
                option.textContent = stream.name;
                streamSelect.appendChild(option);
            });
            console.log('Added', streamsByLevel[levelId].length, 'streams to dropdown');
        }
    });
    
    // Update levels when shift changes
    shiftSelect.addEventListener('change', function() {
        const shiftValue = this.value;
        console.log('Shift changed to:', shiftValue);
        console.log('Available levels for shift:', levelsByShift[shiftValue]);
        
        // Clear current options
        levelSelect.innerHTML = '<option value="">All Levels</option>';
        streamSelect.innerHTML = '<option value="">All Classes</option>';
        
        // Filter levels by shift if shift is selected
        if (shiftValue && levelsByShift[shiftValue]) {
            levelsByShift[shiftValue].forEach(function(level) {
                const option = document.createElement('option');
                option.value = level.id;
                option.textContent = level.name;
                levelSelect.appendChild(option);
            });
            console.log('Added', levelsByShift[shiftValue].length, 'levels to dropdown');
        } else {
            // Show all levels if no shift selected
            allLevels.forEach(function(level) {
                const option = document.createElement('option');
                option.value = level.id;
                option.textContent = level.name;
                levelSelect.appendChild(option);
            });
            console.log('Added', allLevels.length, 'all levels to dropdown');
        }
    });
    
    // Clear filters function
    window.clearFilters = function() {
        document.getElementById('filter-form').reset();
        streamSelect.innerHTML = '<option value="">All Classes</option>';
        
        // Reset level dropdown to show all levels
        levelSelect.innerHTML = '<option value="">All Levels</option>';
        allLevels.forEach(function(level) {
            const option = document.createElement('option');
            option.value = level.id;
            option.textContent = level.name;
            levelSelect.appendChild(option);
        });
        
        window.location.href = '/finance/monthly-class-report/';
    };
    
    // Export CSV function
    window.exportCSV = function() {
        const form = document.getElementById('filter-form');
        const formData = new FormData(form);
        const params = new URLSearchParams();
        
        for (const [key, value] of formData.entries()) {
            if (value) {
                params.append(key, value);
            }
        }
        
        // Download CSV
        const csvUrl = '/finance/monthly-class-report/csv/?' + params.toString();
        window.location.href = csvUrl;
    };
});
