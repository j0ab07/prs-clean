/* Global variables for managing authentication and state */
let accessToken = ''; // Stores user authentication token
let userRole = 'User'; // Tracks user's role (Public, Government, Merchant)
let editingItemId = null; // Tracks ID of critical item being edited
let editingVaccinationId = null; // Tracks ID of vaccination record being edited
let editingIndividualId = null; // Tracks ID of individual record being edited
let editingMerchantId = null; // Tracks ID of merchant record being edited
let editingMerchantStockId = null; // Tracks ID of merchant stock being edited
let editingPurchaseId = null; // Tracks ID of purchase being edited

/* Adds a table row. Text goes in through textContent, so anything a user typed
   (e.g. a shop name containing <script>) is shown as text and never run. */
function addRow(tableBody, cells, actions = [], isOwnRecord = false) {
    const row = tableBody.insertRow();
    row.dataset.isOwnRecord = isOwnRecord;
    cells.forEach(value => {
        row.insertCell().textContent = value ?? 'N/A';
    });
    if (actions.length) {
        const cell = row.insertCell();
        actions.forEach(([label, className, onClick]) => {
            const button = document.createElement('button');
            button.textContent = label;
            button.className = `action-buttons ${className}`;
            button.addEventListener('click', onClick);
            cell.appendChild(button);
        });
    }
}

/* Turns an API error reply into one readable line */
function errorText(data, fallback) {
    const messages = Object.entries(data || {}).map(([field, value]) => {
        const text = [].concat(value).join(' ');
        return ['detail', 'error', 'non_field_errors'].includes(field) ? text : `${field.replace(/_/g, ' ')}: ${text}`;
    });
    return messages.join(' ') || fallback;
}

/* Shows a success (green) or error (red) message */
function showMessage(element, text, success = false) {
    element.textContent = text;
    element.style.color = success ? 'green' : 'red';
}

/* Displays the specified page while hiding others */
function showPage(page) {
    const pages = ['register', 'login', 'welcome', 'dashboard'];
    pages.forEach(p => {
        const element = document.getElementById(`${p}-page`);
        if (element) {
            element.style.display = p === page ? 'flex' : 'none';
        } else {
            console.warn(`Page element '${p}-page' not found`);
        }
    });

    /* Set default dashboard section based on user role */
    if (page === 'dashboard') {
        if (userRole === 'Merchant') {
            showSection('merchant');
        } else if (userRole === 'Public') {
            showSection('individual');
        } else if (userRole === 'Government') {
            showSection('individual');
        }
    }

    /* Update welcome page with user role */
    if (page === 'welcome') {
        const welcomeRole = document.getElementById('welcome-role');
        if (welcomeRole) {
            welcomeRole.textContent = `Welcome, ${userRole}`;
        } else {
            console.warn("Element 'welcome-role' not found");
        }
    }

    /* Clear login and register messages */
    const loginMessage = document.getElementById('login-message');
    const registerMessage = document.getElementById('register-message');
    if (loginMessage) {
        loginMessage.textContent = '';
    } else {
        console.warn("Element 'login-message' not found");
    }
    if (registerMessage) {
        registerMessage.textContent = '';
    } else {
        console.warn("Element 'register-message' not found");
    }
}

/* Toggles visibility of sidebar navigation buttons based on user role */
function toggleSidebarButtons() {
    const buttons = document.querySelectorAll('.nav-buttons button');
    buttons.forEach(button => {
        if (userRole === 'Public' || userRole === 'Government' || userRole === 'Merchant') {
            button.style.display = 'block';
        } else {
            button.style.display = 'none';
        }
    });
}

/* Toggles visibility of Update/Delete buttons for individual records */
function toggleIndividualActions() {
    const rows = document.querySelectorAll('#individual-table tbody tr');
    rows.forEach(row => {
        const isOwnRecord = row.getAttribute('data-is-own-record') === 'true';
        const updateButton = row.querySelector('.update-button');
        const deleteButton = row.querySelector('.delete-button');

        if (!updateButton || !deleteButton) {
            return; // "No records" row
        }

        if (userRole === 'Government') {
            updateButton.style.display = 'inline-block';
            deleteButton.style.display = 'inline-block';
        } else if (userRole === 'Public') {
            updateButton.style.display = isOwnRecord ? 'inline-block' : 'none';
            deleteButton.style.display = 'none';
        } else {
            updateButton.style.display = 'none';
            deleteButton.style.display = 'none';
        }
    });
}

/* Toggles visibility of Update/Delete buttons for merchant records */
function toggleMerchantActions() {
    const rows = document.querySelectorAll('#merchant-table tbody tr');
    rows.forEach(row => {
        const isOwnRecord = row.getAttribute('data-is-own-record') === 'true';
        const updateButton = row.querySelector('.update-button');
        const deleteButton = row.querySelector('.delete-button');

        if (!updateButton || !deleteButton) return; // "No records" row

        if (userRole === 'Government') {
            updateButton.style.display = 'inline-block';
            deleteButton.style.display = 'inline-block';
        } else if (userRole === 'Merchant') {
            updateButton.style.display = isOwnRecord ? 'inline-block' : 'none';
            deleteButton.style.display = 'none';
        } else {
            updateButton.style.display = 'none';
            deleteButton.style.display = 'none';
        }
    });
}

/* Toggles visibility of action buttons for critical items */
function toggleCriticalItemActions() {
    const actionButtons = document.querySelectorAll('#critical-item-table .action-buttons');
    actionButtons.forEach(button => {
        button.style.display = userRole === 'Government' ? 'inline-block' : 'none';
    });
}

/* Government can update and delete; merchants can update their own rows */
function toggleOwnedRows(tableId) {
    document.querySelectorAll(`#${tableId} tbody tr`).forEach(row => {
        const updateButton = row.querySelector('.update-button');
        const deleteButton = row.querySelector('.delete-button');
        if (!updateButton || !deleteButton) return; // "No records" row

        const isOwnRecord = userRole === 'Merchant' && row.dataset.isOwnRecord === 'true';
        updateButton.style.display = userRole === 'Government' || isOwnRecord ? 'inline-block' : 'none';
        deleteButton.style.display = userRole === 'Government' ? 'inline-block' : 'none';
    });
}

/* Toggles visibility of Update/Delete buttons for merchant stock */
function toggleMerchantStockActions() {
    toggleOwnedRows('merchant-stock-table');
}

/* Toggles visibility of Update/Delete buttons for purchases */
function togglePurchaseActions() {
    toggleOwnedRows('purchase-table');
}

/* Toggles visibility of action buttons for vaccination records */
function toggleVaccinationActions() {
    const actionButtons = document.querySelectorAll('#vaccination-table .action-buttons');
    actionButtons.forEach(button => {
        button.style.display = userRole === 'Government' ? 'inline-block' : 'none';
    });
}

/* Displays the specified section while hiding others */
function showSection(section) {
    const sections = [
        'individual', 'merchant', 'critical-item', 'merchant-stock',
        'purchase', 'vaccination', 'government-official', 'access-log'
    ];
    sections.forEach(s => {
        const sectionElement = document.getElementById(`${s}-section`);
        const messageElement = document.getElementById(`${s}-message`);
        if (sectionElement) {
            sectionElement.style.display = s === section ? 'block' : 'none';
        } else {
            console.warn(`Section element '${s}-section' not found`);
        }
        if (messageElement) {
            messageElement.textContent = '';
        } else {
            console.warn(`Message element '${s}-message' not found`);
        }
    });

    /* Load data and configure UI for selected section */
    if (section === 'individual') {
        if (userRole === 'Merchant') {
            document.getElementById('individual-message').textContent = 'Error: Merchants do not have access to individual records.';
            document.querySelector('#individual-table tbody').innerHTML = '<tr><td colspan="5">Access denied</td></tr>';
        } else {
            loadIndividuals();
            cancelIndividualUpdate();
            toggleIndividualActions();
        }
    } else if (section === 'merchant') {
        loadMerchants();
        cancelMerchantUpdate();
        toggleMerchantActions();
    } else if (section === 'critical-item') {
        loadCriticalItems();
        cancelUpdate();
        toggleCriticalItemActions();
    } else if (section === 'merchant-stock') {
        loadStockMerchants();
        loadStockItems();
        loadMerchantStock();
        cancelMerchantStockUpdate();
        toggleMerchantStockActions();
    } else if (section === 'purchase') {
        const purchaseSection = document.getElementById('purchase-section');
        if (purchaseSection) {
            loadPurchasePRSIDs();
            loadPurchaseMerchants();
            loadPurchaseItems();
            loadPurchases();
            cancelPurchaseUpdate();
            togglePurchaseActions();
        } else {
            console.error('Purchase section not found in the DOM');
        }
    } else if (section === 'government-official') {
        if (userRole !== 'Government') {
            document.getElementById('government-official-message').textContent = 'Error: Only government users can view government officials.';
            document.querySelector('#government-official-table tbody').innerHTML = '<tr><td colspan="4">Access denied</td></tr>';
        } else {
            loadGovernmentOfficials();
        }
    } else if (section === 'access-log') {
        if (userRole !== 'Government') {
            document.getElementById('access-log-message').textContent = 'Error: Only government users can view access logs';
            document.querySelector('#access-log-table tbody').innerHTML = '<tr><td colspan="4">Access denied</td></tr>';
        } else {
            loadAccessLogs();
        }
    } else if (section === 'vaccination') {
        loadVaccinationPRSIDs();
        loadVaccinationRecords();
        cancelVaccinationUpdate();
        toggleVaccinationActions();
    }
}

/* Logs out. Reloading the page clears the token and every record shown on it. */
function logout() {
    window.location.reload();
}

/* Loads and displays individual records */
async function loadIndividuals() {
    const tableBody = document.querySelector('#individual-table tbody');
    const message = document.getElementById('individual-message');
    
    if (userRole === 'Merchant') {
        message.textContent = 'Error: Merchants do not have access to individual records.';
        tableBody.innerHTML = '<tr><td colspan="5">Access denied</td></tr>';
        return;
    }
    try {
        const response = await fetch('/api/v1/individuals/', {
            headers: { 
                'Authorization': `Bearer ${accessToken}`,
                'Content-Type': 'application/json'
            }
        });
        
        if (!response.ok) {
            throw new Error('Failed to fetch individuals');
        }
        
        let items = await response.json();
        let userPrsId = null;

        if (userRole === 'Public') {
            const userPrsIdResponse = await fetch('/api/v1/user-profile/', {
                headers: { 
                    'Authorization': `Bearer ${accessToken}`,
                    'Content-Type': 'application/json'
                }
            });
            const userProfile = await userPrsIdResponse.json();
            if (userProfile.prs_id) {
                userPrsId = userProfile.prs_id;
                items = items.filter(item => item.prs_id === userProfile.prs_id);
            } else {
                items = [];
            }
        }

        tableBody.innerHTML = '';
        
        if (items.length === 0) {
            message.textContent = userRole === 'Public' ? 'No individual record found. Create one below.' : 'No individuals found';
            tableBody.innerHTML = '<tr><td colspan="5">No records available</td></tr>';
        } else {
            items.forEach(item => {
                const prsId = item.prs_id || 'N/A';
                const nationalId = item.national_identifier || 'N/A';
                const isOwnRecord = userRole === 'Public' && userPrsId && item.prs_id === userPrsId;
                addRow(tableBody, [
                    `PRS-${prsId.substring(0, 8).toUpperCase()}`,
                    nationalId, // The API only ever sends the last four characters
                    new Date(item.date_of_birth).toLocaleDateString(),
                    new Date(item.created_at).toLocaleString()
                ], [
                    ['Update', 'update-button', () => editIndividualRecord(item.prs_id, item.national_identifier, item.date_of_birth)],
                    ['Delete', 'delete-button', () => deleteIndividual(item.prs_id)]
                ], isOwnRecord);
            });
        }
        toggleIndividualActions();
    } catch (error) {
        showMessage(message, 'Error: ' + error.message);
    }
}

/* Populates individual form for editing */
function editIndividualRecord(prsId, nationalIdentifier, dateOfBirth) {
    if (userRole === 'Public') {
        fetch('/api/v1/user-profile/', {
            headers: { 
                'Authorization': `Bearer ${accessToken}`,
                'Content-Type': 'application/json'
            }
        })
        .then(response => response.json())
        .then(userProfile => {
            if (!userProfile.prs_id || userProfile.prs_id !== prsId) {
                document.getElementById('individual-message').textContent = 'Error: You can only update your own individual record';
                return;
            }
            editingIndividualId = prsId;
            document.getElementById('ind_prs_id').value = prsId;
            document.getElementById('ind_national_identifier').value = nationalIdentifier;
            document.getElementById('ind_national_identifier').disabled = true; // Only an official can change it
            document.getElementById('ind_date_of_birth').value = dateOfBirth;
            document.getElementById('individual-submit').textContent = 'Update Individual';
            document.getElementById('cancel-individual-update').style.display = 'inline-block';
        })
        .catch(error => {
            document.getElementById('individual-message').textContent = 'Error: ' + error.message;
        });
    } else if (userRole === 'Government') {
        editingIndividualId = prsId;
        document.getElementById('ind_prs_id').value = prsId;
        document.getElementById('ind_national_identifier').value = nationalIdentifier;
        document.getElementById('ind_date_of_birth').value = dateOfBirth;
        document.getElementById('individual-submit').textContent = 'Update Individual';
        document.getElementById('cancel-individual-update').style.display = 'inline-block';
    } else {
        document.getElementById('individual-message').textContent = 'Error: Only government users or the individual themselves can update records';
    }
}

/* Resets individual form and clears editing state */
function cancelIndividualUpdate() {
    editingIndividualId = null;
    document.getElementById('individual-form').reset();
    document.getElementById('ind_national_identifier').disabled = false;
    document.getElementById('ind_prs_id').value = '';
    document.getElementById('individual-submit').textContent = 'Create Individual';
    document.getElementById('cancel-individual-update').style.display = 'none';
    document.getElementById('individual-message').textContent = '';
}

/* Deletes an individual record */
async function deleteIndividual(prsId) {
    if (userRole !== 'Government') {
        document.getElementById('individual-message').textContent = 'Error: Only government users can delete individuals';
        return;
    }
    if (!confirm('Are you sure you want to delete this individual?')) return;

    try {
        const response = await fetch(`/api/v1/individuals/${prsId}/`, {
            method: 'DELETE',
            headers: { 'Authorization': `Bearer ${accessToken}` }
        });

        if (response.ok) {
            document.getElementById('individual-message').textContent = 'Individual deleted successfully';
            document.getElementById('individual-message').style.color = 'green';
            loadIndividuals();
            loadVaccinationPRSIDs();
            if (editingIndividualId === prsId) cancelIndividualUpdate();
        } else {
            const error = await response.json();
            document.getElementById('individual-message').textContent = error.detail || 'Failed to delete individual';
        }
    } catch (error) {
        document.getElementById('individual-message').textContent = 'Error: ' + error.message;
    }
}

/* Loads and displays merchant records */
async function loadMerchants() {
    const tableBody = document.querySelector('#merchant-table tbody');
    const message = document.getElementById('merchant-message');
    
    try {
        const response = await fetch('/api/v1/merchants/', {
            headers: { 
                'Authorization': `Bearer ${accessToken}`,
                'Content-Type': 'application/json'
            }
        });
        
        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.detail || 'Failed to fetch merchants');
        }
        
        let items = await response.json();
        let userMerchantId = null;

        if (userRole === 'Merchant') {
            const userProfileResponse = await fetch('/api/v1/user-profile/', {
                headers: { 
                    'Authorization': `Bearer ${accessToken}`,
                    'Content-Type': 'application/json'
                }
            });
            const userProfile = await userProfileResponse.json();
            if (userProfile.merchant_id) {
                userMerchantId = Number(userProfile.merchant_id);
                items = items.filter(item => item.merchant_id === userMerchantId);
            } else {
                items = [];
            }
        }

        tableBody.innerHTML = '';
        
        if (items.length === 0) {
            message.textContent = userRole === 'Merchant' ? 'No merchant record found. Create one below.' : 'No merchants found';
            tableBody.innerHTML = '<tr><td colspan="5">No records available</td></tr>';
        } else {
            items.forEach(item => {
                const isOwnRecord = userRole === 'Merchant' && userMerchantId && item.merchant_id === userMerchantId;
                addRow(tableBody, [item.merchant_id, item.name, item.address, item.created_at], [
                    ['Update', 'update-button', () => editMerchantRecord(item.merchant_id, item.business_license, item.name, item.address)],
                    ['Delete', 'delete-button', () => deleteMerchant(item.merchant_id)]
                ], isOwnRecord);
            });
        }
        toggleMerchantActions();
    } catch (error) {
        showMessage(message, 'Error: ' + error.message);
        tableBody.innerHTML = '<tr><td colspan="5">Unable to load merchants</td></tr>';
    }
}

/* Populates merchant form for editing */
function editMerchantRecord(merchantId, businessLicense, name, address) {
    if (userRole === 'Merchant') {
        fetch('/api/v1/user-profile/', {
            headers: { 
                'Authorization': `Bearer ${accessToken}`,
                'Content-Type': 'application/json'
            }
        })
        .then(response => response.json())
        .then(userProfile => {
            if (!userProfile.merchant_id || Number(userProfile.merchant_id) !== merchantId) {
                document.getElementById('merchant-message').textContent = 'Error: You can only update your own merchant record';
                return;
            }
            editingMerchantId = merchantId;
            document.getElementById('merch_id').value = merchantId;
            document.getElementById('merch_business_license').value = businessLicense;
            document.getElementById('merch_business_license').disabled = true; // Only an official can change it
            document.getElementById('merch_name').value = name;
            document.getElementById('merch_address').value = address;
            document.getElementById('merchant-submit').textContent = 'Update Merchant';
            document.getElementById('cancel-merchant-update').style.display = 'inline-block';
        })
        .catch(error => {
            document.getElementById('merchant-message').textContent = 'Error: ' + error.message;
        });
    } else if (userRole === 'Government') {
        editingMerchantId = merchantId;
        document.getElementById('merch_id').value = merchantId;
        document.getElementById('merch_business_license').value = businessLicense;
        document.getElementById('merch_name').value = name;
        document.getElementById('merch_address').value = address;
        document.getElementById('merchant-submit').textContent = 'Update Merchant';
        document.getElementById('cancel-merchant-update').style.display = 'inline-block';
    } else {
        document.getElementById('merchant-message').textContent = 'Error: Only government users or the merchant themselves can update records';
    }
}

/* Resets merchant form and clears editing state */
function cancelMerchantUpdate() {
    editingMerchantId = null;
    document.getElementById('merchant-form').reset();
    document.getElementById('merch_business_license').disabled = false;
    document.getElementById('merch_id').value = '';
    document.getElementById('merchant-submit').textContent = 'Create Merchant';
    document.getElementById('cancel-merchant-update').style.display = 'none';
    document.getElementById('merchant-message').textContent = '';
}

/* Deletes a merchant record */
async function deleteMerchant(merchantId) {
    if (userRole !== 'Government') {
        document.getElementById('merchant-message').textContent = 'Error: Only government users can delete merchants';
        return;
    }
    if (!confirm('Are you sure you want to delete this merchant?')) return;
    
    try {
        const response = await fetch(`/api/v1/merchants/${merchantId}/`, {
            method: 'DELETE',
            headers: {
                'Authorization': `Bearer ${accessToken}`
            }
        });
        
        if (!response.ok) {
            throw new Error('Failed to delete merchant');
        }
        
        document.getElementById('merchant-message').textContent = 'Merchant deleted successfully!';
        document.getElementById('merchant-message').style.color = 'green';
        loadMerchants();
        if (editingMerchantId === merchantId) cancelMerchantUpdate();
    } catch (error) {
        document.getElementById('merchant-message').textContent = 'Error: ' + error.message;
    }
}

/* Loads and displays critical items */
async function loadCriticalItems() {
    const tableBody = document.querySelector('#critical-item-table tbody');
    const message = document.getElementById('critical-item-message');
    
    try {
        const response = await fetch('/api/v1/critical-items/', {
            headers: { 
                'Authorization': `Bearer ${accessToken}`,
                'Content-Type': 'application/json'
            }
        });
        
        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.detail || 'Failed to fetch critical items');
        }
        
        const items = await response.json();
        tableBody.innerHTML = '';
        
        if (items.length === 0) {
            tableBody.innerHTML = '<tr><td colspan="6">No critical items found</td></tr>';
        } else {
            items.forEach(item => {
                addRow(tableBody, [item.item_id, item.name, item.purchase_limit, item.limit_period, item.allowed_purchase_day], [
                    ['Update', '', () => editCriticalItem(item.item_id, item.name, item.purchase_limit, item.limit_period, item.allowed_purchase_day)],
                    ['Delete', '', () => deleteCriticalItem(item.item_id)]
                ]);
            });
        }
        toggleCriticalItemActions();
    } catch (error) {
        showMessage(message, 'Error: ' + error.message);
        tableBody.innerHTML = '<tr><td colspan="6">Unable to load critical items</td></tr>';
    }
}

/* Populates critical item form for editing */
function editCriticalItem(itemId, name, purchaseLimit, limitPeriod, allowedDay) {
    if (userRole !== 'Government') {
        document.getElementById('critical-item-message').textContent = 'Error: Only government users can update items';
        return;
    }
    editingItemId = itemId;
    document.getElementById('item_id').value = itemId;
    document.getElementById('item_name').value = name;
    document.getElementById('purchase_limit').value = purchaseLimit;
    document.getElementById('limit_period').value = limitPeriod;
    document.getElementById('allowed_day').value = allowedDay || '';
    document.getElementById('critical-item-submit').textContent = 'Update Critical Item';
    document.getElementById('cancel-update').style.display = 'inline-block';
}

/* Resets critical item form and clears editing state */
function cancelUpdate() {
    editingItemId = null;
    document.getElementById('critical-item-form').reset();
    document.getElementById('item_id').value = '';
    document.getElementById('critical-item-submit').textContent = 'Add Critical Item';
    document.getElementById('cancel-update').style.display = 'none';
    document.getElementById('critical-item-message').textContent = '';
}

/* Deletes a critical item */
async function deleteCriticalItem(itemId) {
    if (userRole !== 'Government') {
        document.getElementById('critical-item-message').textContent = 'Error: Only government users can delete items';
        return;
    }
    if (!confirm('Are you sure you want to delete this item?')) return;
    
    try {
        const response = await fetch(`/api/v1/critical-items/${itemId}/`, {
            method: 'DELETE',
            headers: {
                'Authorization': `Bearer ${accessToken}`
            }
        });
        
        if (response.ok) {
            document.getElementById('critical-item-message').textContent = 'Item deleted successfully!';
            document.getElementById('critical-item-message').style.color = 'green';
            loadCriticalItems();
            if (editingItemId === itemId) cancelUpdate();
        } else {
            const errorData = await response.json();
            throw new Error(errorData.detail || 'Failed to delete item');
        }
    } catch (error) {
        document.getElementById('critical-item-message').textContent = 'Error: ' + error.message;
    }
}

/* Loads merchants for stock selection dropdown */
/* Loads merchants for stock selection dropdown */
async function loadStockMerchants() {
    const merchantSelect = document.getElementById('stock_merchant');
    const message = document.getElementById('merchant-stock-message');
    if (!merchantSelect || !message) {
        console.error('Stock merchant select or message element not found in DOM');
        return;
    }

    try {
        // Fetch all merchants
        const response = await fetch('/api/v1/merchants/', {
            headers: { 
                'Authorization': `Bearer ${accessToken}`,
                'Content-Type': 'application/json'
            }
        });
        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.detail || 'Failed to fetch merchants');
        }

        let items = await response.json();

        // Filter merchants for Merchant role
        if (userRole === 'Merchant') {
            const userProfileResponse = await fetch('/api/v1/user-profile/', {
                headers: { 
                    'Authorization': `Bearer ${accessToken}`,
                    'Content-Type': 'application/json'
                }
            });
            if (!userProfileResponse.ok) {
                throw new Error('Failed to fetch user profile');
            }
            const userProfile = await userProfileResponse.json();

            if (!userProfile.merchant_id) {
                console.warn('No merchant_id found in user profile');
                message.textContent = 'Error: No merchant record associated with this user. Create one in Manage Merchants.';
                merchantSelect.innerHTML = '<option value="">No merchants available</option>';
                return;
            }

            // Filter to only the user's merchant_id
            items = items.filter(item => item.merchant_id === userProfile.merchant_id);
        }

        // Populate dropdown
        merchantSelect.innerHTML = '<option value="">Select Merchant ID</option>';
        if (items.length === 0) {
            console.warn('No merchants available after filtering');
            message.textContent = userRole === 'Merchant' ? 'No merchant record found. Create one in Manage Merchants.' : 'No merchants available';
            merchantSelect.innerHTML = '<option value="">No merchants available</option>';
        } else {
            items.forEach(item => {
                if (item.merchant_id) { // Ensure merchant_id exists
                    const option = document.createElement('option');
                    option.value = item.merchant_id;
                    option.textContent = `${item.merchant_id} - ${item.name || 'Unnamed Merchant'}`; // Include name for clarity
                    merchantSelect.appendChild(option);
                } else {
                    console.warn('Merchant item missing merchant_id:', item);
                }
            });
        }
    } catch (error) {
        console.error('Error loading stock merchants:', error);
        showMessage(message, 'Error: ' + error.message);
        merchantSelect.innerHTML = '<option value="">Error loading merchants</option>';
    }
}

/* Loads items for stock selection dropdown */
async function loadStockItems() {
    const itemSelect = document.getElementById('stock_item');
    const message = document.getElementById('merchant-stock-message');
    try {
        const response = await fetch('/api/v1/critical-items/', {
            headers: { 
                'Authorization': `Bearer ${accessToken}`,
                'Content-Type': 'application/json'
            }
        });
        if (!response.ok) {
            throw new Error('Failed to fetch critical items');
        }
        const items = await response.json();
        itemSelect.innerHTML = '<option value="">Select Item ID</option>';
        items.forEach(item => {
            const option = document.createElement('option');
            option.value = item.item_id;
            option.textContent = item.item_id;
            itemSelect.appendChild(option);
        });
    } catch (error) {
        showMessage(message, 'Error: ' + error.message);
    }
}

/* Loads and displays merchant stock records */
async function loadMerchantStock() {
    const tableBody = document.querySelector('#merchant-stock-table tbody');
    const message = document.getElementById('merchant-stock-message');
    if (!tableBody || !message) {
        console.error('Merchant stock table body or message element not found');
        return;
    }
    try {
        const response = await fetch('/api/v1/merchant-stock/', {
            headers: { 
                'Authorization': `Bearer ${accessToken}`,
                'Content-Type': 'application/json'
            }
        });
        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.detail || 'Failed to fetch merchant stock');
        }
        const items = await response.json();
        tableBody.innerHTML = '';
        if (items.length === 0) {
            tableBody.innerHTML = '<tr><td colspan="6">No merchant stock found</td></tr>';
            message.textContent = userRole === 'Merchant' ? 'No stock records found. Add one below.' : 'No merchant stock found';
        } else {
            let userMerchantId = null;
            if (userRole === 'Merchant') {
                const userProfileResponse = await fetch('/api/v1/user-profile/', {
                    headers: { 
                        'Authorization': `Bearer ${accessToken}`,
                        'Content-Type': 'application/json'
                    }
                });
                const userProfile = await userProfileResponse.json();
                userMerchantId = userProfile.merchant_id;
                if (!userMerchantId) {
                    message.textContent = 'Error: No merchant ID associated with this user';
                    tableBody.innerHTML = '<tr><td colspan="6">No merchant ID found</td></tr>';
                    return;
                }
            }
            items.forEach(item => {
                // Ensure item has required fields
                if (!item.stock_id || !item.merchant || !item.item || item.stock_level === undefined || !item.last_updated) {
                    console.warn('Invalid stock item data:', item);
                    message.textContent = 'Error: Invalid stock data';
                    return;
                }
                const isOwnRecord = userRole === 'Merchant' && userMerchantId && item.merchant === userMerchantId;
                addRow(tableBody, [item.stock_id, item.merchant, item.item, item.stock_level, item.last_updated], [
                    ['Update', 'update-button', () => editMerchantStockRecord(item.stock_id, item.merchant, item.item, item.stock_level)],
                    ['Delete', 'delete-button', () => deleteMerchantStock(item.stock_id)]
                ], isOwnRecord);
            });
        }
        toggleMerchantStockActions();
    } catch (error) {
        console.error('Error loading merchant stock:', error);
        showMessage(message, 'Error: ' + error.message);
        tableBody.innerHTML = '<tr><td colspan="6">Unable to load merchant stock</td></tr>';
    }
}

/* Populates merchant stock form for editing */
function editMerchantStockRecord(stockId, merchant, item, stockLevel) {
    if (userRole === 'Merchant') {
        fetch('/api/v1/user-profile/', {
            headers: { 
                'Authorization': `Bearer ${accessToken}`,
                'Content-Type': 'application/json'
            }
        })
        .then(response => response.json())
        .then(userProfile => {
            if (!userProfile.merchant_id || merchant !== userProfile.merchant_id) {
                document.getElementById('merchant-stock-message').textContent = 'Error: You can only update your own merchant stock';
                return;
            }
            editingMerchantStockId = stockId;
            document.getElementById('stock_id').value = stockId;
            document.getElementById('stock_merchant').value = merchant;
            document.getElementById('stock_item').value = item;
            document.getElementById('stock_level').value = stockLevel;
            document.getElementById('merchant-stock-submit').textContent = 'Update Stock';
            document.getElementById('cancel-merchant-stock-update').style.display = 'inline-block';
        })
        .catch(error => {
            document.getElementById('merchant-stock-message').textContent = 'Error: ' + error.message;
        });
    } else if (userRole === 'Government') {
        editingMerchantStockId = stockId;
        document.getElementById('stock_id').value = stockId;
        document.getElementById('stock_merchant').value = merchant;
        document.getElementById('stock_item').value = item;
        document.getElementById('stock_level').value = stockLevel;
        document.getElementById('merchant-stock-submit').textContent = 'Update Stock';
        document.getElementById('cancel-merchant-stock-update').style.display = 'inline-block';
    } else {
        document.getElementById('merchant-stock-message').textContent = 'Error: Only government or merchant users can update merchant stock';
    }
}

/* Resets merchant stock form and clears editing state */
function cancelMerchantStockUpdate() {
    editingMerchantStockId = null;
    document.getElementById('merchant-stock-form').reset();
    document.getElementById('stock_id').value = '';
    document.getElementById('stock_merchant').value = '';
    document.getElementById('stock_item').value = '';
    document.getElementById('merchant-stock-submit').textContent = 'Add Stock';
    document.getElementById('cancel-merchant-stock-update').style.display = 'none';
    document.getElementById('merchant-stock-message').textContent = '';
}

/* Deletes a merchant stock record */
async function deleteMerchantStock(stockId) {
    if (userRole !== 'Government') {
        document.getElementById('merchant-stock-message').textContent = 'Error: Only government users can delete merchant stock';
        return;
    }
    if (!confirm('Are you sure you want to delete this stock record?')) return;
    
    try {
        const response = await fetch(`/api/v1/merchant-stock/${stockId}/`, {
            method: 'DELETE',
            headers: {
                'Authorization': `Bearer ${accessToken}`
            }
        });
        
        if (!response.ok) {
            throw new Error('Failed to delete merchant stock');
        }
        
        document.getElementById('merchant-stock-message').textContent = 'Stock record deleted successfully!';
        document.getElementById('merchant-stock-message').style.color = 'green';
        loadMerchantStock();
        if (editingMerchantStockId === stockId) cancelMerchantStockUpdate();
    } catch (error) {
        document.getElementById('merchant-stock-message').textContent = 'Error: ' + error.message;
    }
}

/* Loads and displays purchase records */
async function loadPurchases() {
    const tableBody = document.querySelector('#purchase-table tbody');
    const message = document.getElementById('purchase-message');
    if (!tableBody || !message) {
        console.error('Purchase table body or message element not found in the DOM');
        return;
    }
    try {
        const response = await fetch('/api/v1/purchases/', {
            headers: { 
                'Authorization': `Bearer ${accessToken}`,
                'Content-Type': 'application/json'
            }
        });
        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.detail || 'Failed to fetch purchases');
        }
        const purchases = await response.json();
        tableBody.innerHTML = '';
        if (purchases.length === 0) {
            tableBody.innerHTML = '<tr><td colspan="6">No purchases found</td></tr>';
        } else {
            let userMerchantId = null;
            if (userRole === 'Merchant') {
                const userProfileResponse = await fetch('/api/v1/user-profile/', {
                    headers: { 
                        'Authorization': `Bearer ${accessToken}`,
                        'Content-Type': 'application/json'
                    }
                });
                const userProfile = await userProfileResponse.json();
                userMerchantId = userProfile.merchant_id;
            }

            purchases.forEach(purchase => {
                const isOwnRecord = userRole === 'Merchant' && userMerchantId && purchase.merchant === userMerchantId;
                addRow(tableBody, [purchase.purchase_id, purchase.prs_id, purchase.merchant, purchase.item, purchase.quantity], [
                    ['Update', 'update-button', () => editPurchaseRecord(purchase.purchase_id, purchase.prs_id, purchase.merchant, purchase.item, purchase.quantity)],
                    ['Delete', 'delete-button', () => deletePurchase(purchase.purchase_id)]
                ], isOwnRecord);
            });
        }
        togglePurchaseActions();
    } catch (error) {
        showMessage(message, 'Error: ' + error.message);
        tableBody.innerHTML = '<tr><td colspan="6">Unable to load purchases</td></tr>';
    }
}

/* Suggests PRS IDs for the purchase form. Merchants cannot list people, so they type the customer's ID. */
async function loadPurchasePRSIDs() {
    const prsInput = document.getElementById('purchase_prs_id');
    const suggestions = document.getElementById('purchase-prs-ids');
    const message = document.getElementById('purchase-message');
    suggestions.replaceChildren();
    if (userRole === 'Merchant') return;

    try {
        const response = await fetch('/api/v1/individuals/', {
            headers: { 'Authorization': `Bearer ${accessToken}` }
        });
        const data = await response.json();
        if (!response.ok) throw new Error(errorText(data, 'Failed to load individuals'));

        data.forEach(item => {
            const option = document.createElement('option');
            option.value = item.prs_id;
            suggestions.appendChild(option);
        });
        if (userRole === 'Public' && data.length === 1) prsInput.value = data[0].prs_id;
    } catch (error) {
        showMessage(message, 'Error: ' + error.message);
    }
}

/* Loads merchants for purchase form dropdown */
async function loadPurchaseMerchants() {
    const merchantSelect = document.getElementById('purchase_merchant');
    const message = document.getElementById('purchase-message');
    if (!merchantSelect || !message) {
        console.error('Purchase merchant select or message element not found in the DOM');
        return;
    }
    try {
        const response = await fetch('/api/v1/merchants/', {
            headers: { 
                'Authorization': `Bearer ${accessToken}`,
                'Content-Type': 'application/json'
            }
        });
        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.detail || 'Failed to fetch merchants');
        }
        let items = await response.json();
        if (userRole === 'Merchant') {
            const userProfileResponse = await fetch('/api/v1/user-profile/', {
                headers: { 
                    'Authorization': `Bearer ${accessToken}`,
                    'Content-Type': 'application/json'
                }
            });
            const userProfile = await userProfileResponse.json();
            if (userProfile.merchant_id) {
                items = items.filter(item => item.merchant_id === userProfile.merchant_id);
            } else {
                items = [];
            }
        }
        merchantSelect.innerHTML = '<option value="">Select Merchant ID</option>';
        if (items.length === 0) {
            merchantSelect.innerHTML = '<option value="">No merchants available</option>';
        } else {
            items.forEach(item => {
                const option = document.createElement('option');
                option.value = item.merchant_id;
                option.textContent = item.merchant_id;
                merchantSelect.appendChild(option);
            });
        }
    } catch (error) {
        showMessage(message, 'Error: ' + error.message);
        merchantSelect.innerHTML = '<option value="">No merchants available</option>';
    }
}

/* Loads items for purchase form dropdown */
async function loadPurchaseItems() {
    const itemSelect = document.getElementById('purchase_item');
    const message = document.getElementById('purchase-message');
    if (!itemSelect || !message) {
        console.error('Purchase item select or message element not found in the DOM');
        return;
    }
    try {
        const response = await fetch('/api/v1/merchant-stock/', {
            headers: { 
                'Authorization': `Bearer ${accessToken}`,
                'Content-Type': 'application/json'
            }
        });
        if (!response.ok) {
            throw new Error('Failed to fetch merchant stock');
        }
        const items = await response.json();
        const uniqueItemIds = [...new Set(items.map(item => item.item))];
        itemSelect.innerHTML = '<option value="">Select Item ID</option>';
        uniqueItemIds.forEach(itemId => {
            const option = document.createElement('option');
            option.value = itemId;
            option.textContent = itemId;
            itemSelect.appendChild(option);
        });
    } catch (error) {
        showMessage(message, 'Error: ' + error.message);
        itemSelect.innerHTML = '<option value="">Error loading items</option>';
    }
}

/* Populates purchase form for editing */
function editPurchaseRecord(purchaseId, prsId, merchant, item, quantity) {
    if (userRole === 'Public') {
        document.getElementById('purchase-message').textContent = 'Error: Public users cannot update purchases';
        return;
    }
    if (userRole === 'Merchant') {
        fetch('/api/v1/user-profile/', {
            headers: { 
                'Authorization': `Bearer ${accessToken}`,
                'Content-Type': 'application/json'
            }
        })
        .then(response => response.json())
        .then(userProfile => {
            if (!userProfile.merchant_id || merchant !== userProfile.merchant_id) {
                document.getElementById('purchase-message').textContent = 'Error: You can only update your own purchases';
                return;
            }
            editingPurchaseId = purchaseId;
            document.getElementById('purchase_id').value = purchaseId;
            document.getElementById('purchase_prs_id').value = prsId;
            document.getElementById('purchase_merchant').value = merchant;
            document.getElementById('purchase_item').value = item;
            document.getElementById('purchase_quantity').value = quantity;
            document.getElementById('purchase-submit').textContent = 'Update Purchase';
            document.getElementById('cancel-purchase-update').style.display = 'inline-block';
        })
        .catch(error => {
            document.getElementById('purchase-message').textContent = 'Error: ' + error.message;
        });
    } else if (userRole === 'Government') {
        editingPurchaseId = purchaseId;
        document.getElementById('purchase_id').value = purchaseId;
        document.getElementById('purchase_prs_id').value = prsId;
        document.getElementById('purchase_merchant').value = merchant;
        document.getElementById('purchase_item').value = item;
        document.getElementById('purchase_quantity').value = quantity;
        document.getElementById('purchase-submit').textContent = 'Update Purchase';
        document.getElementById('cancel-purchase-update').style.display = 'inline-block';
    }
}

/* Resets purchase form and clears editing state */
function cancelPurchaseUpdate() {
    editingPurchaseId = null;
    const purchaseIdInput = document.getElementById('purchase_id');
    const prsSelect = document.getElementById('purchase_prs_id');
    const merchantSelect = document.getElementById('purchase_merchant');
    const itemSelect = document.getElementById('purchase_item');
    const quantityInput = document.getElementById('purchase_quantity');
    const submitButton = document.getElementById('purchase-submit');
    const cancelButton = document.getElementById('cancel-purchase-update');

    if (!purchaseIdInput || !prsSelect || !merchantSelect || !itemSelect || !quantityInput || !submitButton || !cancelButton) {
        console.error('One or more purchase form elements not found in the DOM');
        return;
    }

    purchaseIdInput.value = '';
    prsSelect.value = '';
    merchantSelect.value = '';
    itemSelect.value = '';
    quantityInput.value = '';
    submitButton.textContent = 'Add Purchase';
    cancelButton.style.display = 'none';
    const message = document.getElementById('purchase-message');
    if (message) {
        message.textContent = userRole === 'Public' ? 'Read-only access: You can initiate purchases but cannot modify existing ones.' : '';
    }
}

/* Deletes a purchase record */
async function deletePurchase(purchaseId) {
    if (userRole !== 'Government') {
        document.getElementById('purchase-message').textContent = 'Error: Only government users can delete purchases';
        return;
    }
    const message = document.getElementById('purchase-message');
    try {
        const response = await fetch(`/api/v1/purchases/${purchaseId}/`, {
            method: 'DELETE',
            headers: { 'Authorization': `Bearer ${accessToken}` }
        });
        if (response.ok) {
            message.textContent = 'Purchase deleted successfully!';
            message.style.color = 'green';
            loadPurchases();
        } else {
            const errorData = await response.json();
            message.textContent = errorData.detail || 'Failed to delete purchase';
        }
    } catch (error) {
        showMessage(message, 'Error: ' + error.message);
    }
}

/* Loads and displays vaccination records */
async function loadVaccinationRecords() {
    const tableBody = document.querySelector('#vaccination-table tbody');
    const message = document.getElementById('vaccination-message');
    try {
        const response = await fetch('/api/v1/vaccination-records/', {
            headers: { 'Authorization': `Bearer ${accessToken}` }
        });
        const data = await response.json();
        if (response.ok) {
            tableBody.innerHTML = '';
            data.forEach(item => {
                addRow(tableBody, [
                    item.record_id,
                    `PRS-${item.prs_id.substring(0, 8).toUpperCase()}`,
                    item.vaccine_type,
                    item.dose_number,
                    new Date(item.vaccination_date).toLocaleDateString(),
                    item.status
                ], [
                    ['Update', '', () => editVaccinationRecord(item.record_id, item.prs_id, item.vaccine_type, item.manufacturer, item.dose_number, item.batch_number, item.vaccination_date, item.administered_by, item.status)],
                    ['Delete', '', () => deleteVaccinationRecord(item.record_id)]
                ]);
            });
            toggleVaccinationActions();
        } else {
            message.textContent = data.detail || 'Failed to load vaccination records';
        }
    } catch (error) {
        showMessage(message, 'Error: ' + error.message);
    }
}

/* Loads PRS IDs for vaccination form dropdown */
async function loadVaccinationPRSIDs() {
    const prsSelect = document.getElementById('vacc_prs_id');
    const message = document.getElementById('vaccination-message');
    try {
        const response = await fetch('/api/v1/individuals/', {
            headers: { 'Authorization': `Bearer ${accessToken}` }
        });
        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.detail || 'Failed to load individuals');
        }

        let data = await response.json();
        if (userRole === 'Public') {
            const userProfileResponse = await fetch('/api/v1/user-profile/', {
                headers: { 
                    'Authorization': `Bearer ${accessToken}`,
                    'Content-Type': 'application/json'
                }
            });
            const userProfile = await userProfileResponse.json();
            if (userProfile.prs_id) {
                data = data.filter(item => item.prs_id === userProfile.prs_id);
            } else {
                data = [];
            }
        }

        prsSelect.innerHTML = '<option value="">Select PRS ID</option>';
        if (data.length === 0) {
            prsSelect.innerHTML = '<option value="">No PRS ID available</option>';
        } else {
            data.forEach(item => {
                const option = document.createElement('option');
                option.value = item.prs_id;
                option.textContent = item.prs_id;
                prsSelect.appendChild(option);
            });
        }
    } catch (error) {
        showMessage(message, 'Error: ' + error.message);
        prsSelect.innerHTML = '<option value="">Error loading PRS IDs</option>';
    }
}

/* Populates vaccination form for editing */
function editVaccinationRecord(recordId, prsId, vaccineType, manufacturer, doseNumber, batchNumber, vaccinationDate, administeredBy, status) {
    if (userRole !== 'Government') {
        document.getElementById('vaccination-message').textContent = 'Error: Only government users can update vaccination records';
        return;
    }
    editingVaccinationId = recordId;
    document.getElementById('vacc_record_id').value = recordId;
    document.getElementById('vacc_prs_id').value = prsId;
    document.getElementById('vaccine_type').value = vaccineType;
    document.getElementById('manufacturer').value = manufacturer || '';
    document.getElementById('dose_number').value = doseNumber;
    document.getElementById('batch_number').value = batchNumber || '';
    document.getElementById('vaccination_date').value = vaccinationDate;
    document.getElementById('administered_by').value = administeredBy || '';
    document.getElementById('status').value = status;
    document.getElementById('vaccination-submit').textContent = 'Update Vaccination Record';
    document.getElementById('cancel-vaccination-update').style.display = 'inline-block';
}

/* Resets vaccination form and clears editing state */
function cancelVaccinationUpdate() {
    editingVaccinationId = null;
    document.getElementById('vaccination-form').reset();
    document.getElementById('vacc_record_id').value = '';
    document.getElementById('vaccination-submit').textContent = 'Add Vaccination Record';
    document.getElementById('cancel-vaccination-update').style.display = 'none';
    document.getElementById('vaccination-message').textContent = '';
}

/* Deletes a vaccination record */
async function deleteVaccinationRecord(recordId) {
    if (userRole !== 'Government') {
        document.getElementById('vaccination-message').textContent = 'Error: Only government users can delete vaccination records';
        return;
    }
    if (!confirm('Are you sure you want to delete this vaccination record?')) return;

    try {
        const response = await fetch(`/api/v1/vaccination-records/${recordId}/`, {
            method: 'DELETE',
            headers: { 'Authorization': `Bearer ${accessToken}` }
        });

        if (response.ok) {
            document.getElementById('vaccination-message').textContent = 'Vaccination record deleted successfully';
            document.getElementById('vaccination-message').style.color = 'green';
            loadVaccinationRecords();
            if (editingVaccinationId === recordId) cancelVaccinationUpdate();
        } else {
            const error = await response.json();
            document.getElementById('vaccination-message').textContent = error.detail || 'Failed to delete vaccination record';
        }
    } catch (error) {
        document.getElementById('vaccination-message').textContent = 'Error: ' + error.message;
    }
}

/* Loads and displays government official records */
async function loadGovernmentOfficials() {
    const tableBody = document.querySelector('#government-official-table tbody');
    const message = document.getElementById('government-official-message');
    
    if (userRole !== 'Government') {
        message.textContent = 'Error: Only government users can view government officials.';
        tableBody.innerHTML = '<tr><td colspan="4">Access denied</td></tr>';
        return;
    }

    try {
        const response = await fetch('/api/v1/government-officials/', {
            headers: { 'Authorization': `Bearer ${accessToken}` }
        });
        const data = await response.json();
        if (response.ok) {
            tableBody.innerHTML = '';
            if (data.length === 0) {
                message.textContent = 'No government official record found for this user.';
                tableBody.innerHTML = '<tr><td colspan="4">No records available</td></tr>';
            } else {
                data.forEach(item => {
                    addRow(tableBody, [item.official_id, item.username, item.role, item.created_at]);
                });
                message.textContent = '';
            }
        } else {
            message.textContent = data.detail || 'Failed to load your official record.';
        }
    } catch (error) {
        showMessage(message, 'Error: ' + error.message);
    }
}

/* Loads and displays access logs */
async function loadAccessLogs() {
    const tableBody = document.querySelector('#access-log-table tbody');
    const message = document.getElementById('access-log-message');
    
    if (userRole !== 'Government') {
        message.textContent = 'Error: Only government users can view access logs';
        tableBody.innerHTML = '';
        return;
    }

    try {
        const response = await fetch('/api/v1/access-logs/', {
            headers: { 
                'Authorization': `Bearer ${accessToken}`,
                'Content-Type': 'application/json'
            }
        });
        const data = await response.json();
        
        if (response.ok) {
            tableBody.innerHTML = '';
            data.forEach(item => {
                addRow(tableBody, [item.log_id, item.official_username, item.action, item.timestamp]);
            });
            if (data.length === 0) {
                message.textContent = 'No access logs found';
                tableBody.innerHTML = '<tr><td colspan="4">No records available</td></tr>';
            }
        } else {
            message.textContent = data.detail || 'Failed to load access logs';
        }
    } catch (error) {
        showMessage(message, 'Error: ' + error.message);
    }
}

/* Form submission handlers */
document.getElementById('register-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const username = document.getElementById('reg_username').value;
    const password = document.getElementById('reg_password').value;
    const role = document.getElementById('reg_role').value;
    const message = document.getElementById('register-message');

    try {
        const response = await fetch('/api/v1/register/', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ username, password, role })
        });
        
        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorText(errorData, 'Registration failed'));
        }

        showPage('login');
        showMessage(document.getElementById('login-message'), 'Registration successful! Please login.', true);
    } catch (error) {
        showMessage(message, 'Error: ' + error.message);
    }
});

document.getElementById('login-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const usernameInput = document.getElementById('username').value;
    const password = document.getElementById('password').value;
    const message = document.getElementById('login-message');
    try {
        const tokenResponse = await fetch('/api/token/', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ username: usernameInput, password })
        });
        const tokenData = await tokenResponse.json();
        if (!tokenResponse.ok) {
            showMessage(message, errorText(tokenData, 'Login failed'));
            return;
        }
        accessToken = tokenData.access;

        const profileResponse = await fetch('/api/v1/user-profile/', {
            headers: { 'Authorization': `Bearer ${accessToken}` }
        });
        const profile = await profileResponse.json();
        if (!profileResponse.ok) throw new Error(errorText(profile, 'Could not load your profile'));

        userRole = profile.role.charAt(0).toUpperCase() + profile.role.slice(1);
        document.getElementById('user-role').textContent = userRole;
        showPage('welcome');
        toggleSidebarButtons();
    } catch (error) {
        showMessage(message, 'Error: ' + error.message);
    }
});

document.getElementById('individual-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const prs_id = document.getElementById('ind_prs_id').value;
    const national_identifier = document.getElementById('ind_national_identifier').value;
    const date_of_birth = document.getElementById('ind_date_of_birth').value;
    const message = document.getElementById('individual-message');

    const data = { date_of_birth };
    if (!national_identifier.includes('•')) data.national_identifier = national_identifier; // Skip it if still masked

    const url = editingIndividualId ? 
        `/api/v1/individuals/${editingIndividualId}/` : 
        '/api/v1/individuals/';
    const method = editingIndividualId ? 'PATCH' : 'POST';

    try {
        const response = await fetch(url, {
            method: method,
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${accessToken}`
            },
            body: JSON.stringify(data)
        });
        const result = await response.json();

        if (response.ok) {
            const done = editingIndividualId ? 'Individual updated successfully!' : `Individual created: PRS ID ${result.prs_id}`;
            cancelIndividualUpdate();
            showMessage(message, done, true);
            loadIndividuals();
            loadVaccinationPRSIDs();
            loadPurchasePRSIDs();
        } else {
            showMessage(message, errorText(result, 'Failed to save individual'));
        }
    } catch (error) {
        showMessage(message, 'Error: ' + error.message);
    }
});

document.getElementById('merchant-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const business_license = document.getElementById('merch_business_license').value;
    const name = document.getElementById('merch_name').value;
    const address = document.getElementById('merch_address').value;
    const message = document.getElementById('merchant-message');

    const data = { name, address };
    if (!business_license.includes('•')) data.business_license = business_license; // Skip it if still masked

    const url = editingMerchantId ? 
        `/api/v1/merchants/${editingMerchantId}/` : 
        '/api/v1/merchants/';
    const method = editingMerchantId ? 'PATCH' : 'POST';

    try {
        const response = await fetch(url, {
            method: method,
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${accessToken}`
            },
            body: JSON.stringify(data)
        });
        const result = await response.json();

        if (response.ok) {
            const done = editingMerchantId ? 'Merchant updated successfully!' : `Merchant created: ID ${result.merchant_id}`;
            cancelMerchantUpdate();
            showMessage(message, done, true);
            loadMerchants();
            loadStockMerchants();
            loadPurchaseMerchants();
        } else {
            showMessage(message, errorText(result, 'Failed to save merchant'));
        }
    } catch (error) {
        showMessage(message, 'Error: ' + error.message);
    }
});

document.getElementById('critical-item-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    
    const item = {
        name: document.getElementById('item_name').value,
        purchase_limit: parseInt(document.getElementById('purchase_limit').value),
        limit_period: document.getElementById('limit_period').value,
        allowed_purchase_day: document.getElementById('allowed_day').value || null
    };
    
    if (item.purchase_limit <= 0) {
        document.getElementById('critical-item-message').textContent = 'Error: Purchase limit must be positive';
        return;
    }

    const message = document.getElementById('critical-item-message');
    const url = editingItemId ? 
        `/api/v1/critical-items/${editingItemId}/` : 
        '/api/v1/critical-items/';
    const method = editingItemId ? 'PATCH' : 'POST';

    try {
        const response = await fetch(url, {
            method: method,
            headers: {
                'Authorization': `Bearer ${accessToken}`,
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(item)
        });
        
        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorText(errorData, 'Failed to save item'));
        }
        
        const done = editingItemId ? 'Item updated successfully!' : 'Item added successfully!';
        cancelUpdate();
        showMessage(message, done, true);
        loadCriticalItems();
    } catch (error) {
        showMessage(message, 'Error: ' + error.message);
    }
});

document.getElementById('merchant-stock-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const merchant = document.getElementById('stock_merchant').value;
    const item = document.getElementById('stock_item').value;
    const stock_level = document.getElementById('stock_level').value;
    const message = document.getElementById('merchant-stock-message');

    if (!merchant || isNaN(merchant) || merchant <= 0) {
        message.textContent = 'Error: Merchant ID must be a positive number';
        return;
    }
    if (!item || isNaN(item) || item <= 0) {
        message.textContent = 'Error: Item ID must be a positive number';
        return;
    }
    if (!stock_level || isNaN(stock_level) || stock_level < 0) {
        message.textContent = 'Error: Stock level must be a non-negative number';
        return;
    }

    const data = {
        merchant: parseInt(merchant),
        item: parseInt(item),
        stock_level: parseInt(stock_level)
    };

    const url = editingMerchantStockId ? 
        `/api/v1/merchant-stock/${editingMerchantStockId}/` : 
        '/api/v1/merchant-stock/';
    const method = editingMerchantStockId ? 'PATCH' : 'POST';

    try {
        const response = await fetch(url, {
            method: method,
            headers: {
                'Authorization': `Bearer ${accessToken}`,
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(data)
        });

        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorText(errorData, 'Failed to save stock'));
        }

        const done = editingMerchantStockId ? 'Stock updated successfully!' : 'Stock added successfully!';
        cancelMerchantStockUpdate();
        showMessage(message, done, true);
        loadMerchantStock();
    } catch (error) {
        showMessage(message, 'Error: ' + error.message);
    }
});

document.getElementById('purchase-form').addEventListener('submit', async (e) => {
    e.preventDefault();

    const data = {
        prs_id: document.getElementById('purchase_prs_id').value,
        merchant: parseInt(document.getElementById('purchase_merchant').value),
        item: parseInt(document.getElementById('purchase_item').value),
        quantity: parseInt(document.getElementById('purchase_quantity').value)
    };

    if (userRole === 'Public') {
        if (!data.prs_id) {
            document.getElementById('purchase-message').textContent = 'Error: You must create an individual record first to get a PRS ID.';
            return;
        }
        if (!data.merchant) {
            document.getElementById('purchase-message').textContent = 'Error: You must specify a merchant to initiate a purchase.';
            return;
        }
        const userProfileResponse = await fetch('/api/v1/user-profile/', {
            headers: { 
                'Authorization': `Bearer ${accessToken}`,
                'Content-Type': 'application/json'
            }
        });
        const userProfile = await userProfileResponse.json();
        if (userProfile.prs_id !== data.prs_id) {
            document.getElementById('purchase-message').textContent = 'Error: You can only initiate purchases for your own PRS ID.';
            return;
        }
    }

    if (userRole === 'Merchant') {
        const userProfileResponse = await fetch('/api/v1/user-profile/', {
            headers: { 
                'Authorization': `Bearer ${accessToken}`,
                'Content-Type': 'application/json'
            }
        });
        const userProfile = await userProfileResponse.json();
        if (!userProfile.merchant_id || data.merchant !== userProfile.merchant_id) {
            document.getElementById('purchase-message').textContent = 'Error: You can only record purchases for your own merchant ID.';
            return;
        }
    }

    if (data.quantity <= 0) {
        document.getElementById('purchase-message').textContent = 'Error: Quantity must be positive';
        return;
    }

    const message = document.getElementById('purchase-message');
    const url = editingPurchaseId ? 
        `/api/v1/purchases/${editingPurchaseId}/` : 
        '/api/v1/purchases/';
    const method = editingPurchaseId ? 'PATCH' : 'POST';

    try {
        const response = await fetch(url, {
            method: method,
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${accessToken}`
            },
            body: JSON.stringify(data)
        });
        const result = await response.json();

        if (response.ok) {
            const done = editingPurchaseId ? 'Purchase updated successfully!' : 'Purchase recorded successfully!';
            cancelPurchaseUpdate();
            showMessage(message, done, true);
            loadPurchases();
        } else {
            showMessage(message, errorText(result, 'Failed to save purchase'));
        }
    } catch (error) {
        showMessage(message, 'Error: ' + error.message);
    }
});

document.getElementById('vaccination-form').addEventListener('submit', async (e) => {
    e.preventDefault();

    const data = {
        prs_id: document.getElementById('vacc_prs_id').value,
        vaccine_type: document.getElementById('vaccine_type').value,
        manufacturer: document.getElementById('manufacturer').value || null,
        dose_number: parseInt(document.getElementById('dose_number').value),
        batch_number: document.getElementById('batch_number').value || null,
        vaccination_date: document.getElementById('vaccination_date').value,
        administered_by: document.getElementById('administered_by').value || null,
        status: document.getElementById('status').value
    };

    if (data.dose_number <= 0) {
        document.getElementById('vaccination-message').textContent = 'Error: Dose number must be positive';
        return;
    }

    const message = document.getElementById('vaccination-message');
    const url = editingVaccinationId ? 
        `/api/v1/vaccination-records/${editingVaccinationId}/` : 
        '/api/v1/vaccination-records/upload/';
    const method = editingVaccinationId ? 'PATCH' : 'POST';

    try {
        const response = await fetch(url, {
            method: method,
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${accessToken}`
            },
            body: JSON.stringify(data)
        });
        const result = await response.json();

        if (response.ok) {
            const done = editingVaccinationId ? 'Vaccination record updated successfully!' : 'Vaccination record added successfully!';
            cancelVaccinationUpdate();
            showMessage(message, done, true);
            loadVaccinationRecords();
        } else {
            showMessage(message, errorText(result, 'Failed to save vaccination record'));
        }
    } catch (error) {
        showMessage(message, 'Error: ' + error.message);
    }
});
