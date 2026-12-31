console.log("🚀🚀🚀 HELLO FROM GAME.JS! I AM ACTUALLY RUNNING! 🚀🚀🚀");
// =========================================================
// --- SMART CACHE & GHOST SESSION BUSTER ---
// =========================================================

let serverWsUrl = null;

try {
    const xhr = new XMLHttpRequest();
    xhr.open('GET', '/api/version', false); 
    xhr.send();
    
    if (xhr.status === 200) {
        const versionPayload = JSON.parse(xhr.responseText);
        const serverVersion = versionPayload.version;
        if (versionPayload.wsUrl) {
            serverWsUrl = versionPayload.wsUrl;
        }
        const savedVersion = sessionStorage.getItem('serverVersion');
        
        if (savedVersion && savedVersion !== serverVersion) {
            sessionStorage.clear(); 
            sessionStorage.setItem('serverVersion', serverVersion); 
            window.location.reload(); 
            throw new Error("Restarting app to clear cache..."); 
        } else if (!savedVersion) {
            sessionStorage.setItem('serverVersion', serverVersion);
        }
    }
} catch(e) {
    console.warn("Version check bypassed.", e);
}

// =========================================================
// --- START OF LOBBY SYSTEM ---
// =========================================================
if (!sessionStorage.getItem('simCode')) {
    const lobbyHTML = `
    <div id="lobby-container" style="position: fixed; top: 0; left: 0; width: 100vw; height: 100vh; background: #1a1a2e; z-index: 99999; display: flex; justify-content: center; align-items: center; color: white; font-family: sans-serif;">
        <style>
            .modal { background: #16213e; padding: 40px; border-radius: 12px; text-align: center; box-shadow: 0 8px 32px rgba(0,0,0,0.5); width: 350px; }
            h1 { color: #e94560; font-size: 24px; margin-bottom: 20px;}
            h2 { color: #e94560; font-size: 20px;}
            button { background: #0f3460; color: white; border: 2px solid #e94560; padding: 12px 20px; margin: 10px 0; font-size: 16px; border-radius: 8px; cursor: pointer; width: 100%; transition: 0.3s; }
            button:hover { background: #e94560; }
            input { padding: 12px; font-size: 16px; margin: 10px 0; width: 100%; box-sizing: border-box; border-radius: 8px; border: none; outline: none; }
        </style>
        
        <div id="main-menu" class="modal">
            <h1>One Piece TCG Simulator</h1>
            <button onclick="showStart()">Start Lobby</button>
            <button onclick="showEnter()">Enter Lobby</button>
        </div>

        <div id="start-menu" class="modal" style="display:none;">
            <h2>Start Lobby</h2>
            <button onclick="createCode()">Generate Access Code</button>
            <h3 id="room-code" style="color: #4cd137;"></h3>
            <button id="start-btn" style="display:none;" onclick="joinGame('start')">Enter Match</button>
        </div>

        <div id="enter-menu" class="modal" style="display:none;">
            <h2>Enter Lobby</h2>
            <input type="text" id="guest-code" placeholder="Enter Access Code">
            <button onclick="joinGame('enter')">Join Match</button>
        </div>
    </div>
    `;
    
    const initLobby = () => { document.body.innerHTML = lobbyHTML; };
    if (document.body) { initLobby(); } else { document.addEventListener('DOMContentLoaded', initLobby); }

    let generatedCode = "";
    window.showStart = () => { document.getElementById('main-menu').style.display = 'none'; document.getElementById('start-menu').style.display = 'block'; };
    window.showEnter = () => { document.getElementById('main-menu').style.display = 'none'; document.getElementById('enter-menu').style.display = 'block'; };
    
    window.createCode = () => {
        generatedCode = Math.floor(1000 + Math.random() * 9000).toString();
        document.getElementById('room-code').innerText = "Code: " + generatedCode;
        document.getElementById('start-btn').style.display = 'block';
    };

    window.joinGame = (type) => {
        let code = type === 'start' ? generatedCode : document.getElementById('guest-code').value;
        if (!code) return alert("Please enter the access code.");
        
        const hiddenID = "Player_" + Math.floor(Math.random() * 1000000);
        
        sessionStorage.setItem('simName', hiddenID);
        sessionStorage.setItem('simCode', code);
        window.location.reload(); 
    };
    
    throw new Error("Waiting for lobby setup...");
}

// ---------------------------------------------------------
// WebSocket Interception
// ---------------------------------------------------------
const simName = sessionStorage.getItem('simName');
const simCode = sessionStorage.getItem('simCode');

window.addEventListener('DOMContentLoaded', () => {
    const leaveBtn = document.createElement('button');
    leaveBtn.innerText = "Leave Lobby (" + simCode + ")";
    leaveBtn.style.cssText = "position:fixed; bottom:20px; right:20px; z-index:99999; background:#e94560; color:white; border:2px solid #fff; padding:10px 15px; border-radius:8px; cursor:pointer; font-weight:bold; box-shadow: 0 4px 6px rgba(0,0,0,0.3);";
    leaveBtn.onclick = () => {
        sessionStorage.clear();
        window.location.reload();
    };
    document.body.appendChild(leaveBtn);

    const endRoundBtn = document.createElement('button');
    endRoundBtn.id = 'end-round-btn';
    endRoundBtn.innerText = "End Round";
    endRoundBtn.style.cssText = "position:fixed; bottom:70px; right:20px; z-index:99999; background:#f0932b; color:white; border:2px solid #fff; padding:10px 15px; border-radius:8px; cursor:pointer; font-weight:bold; box-shadow: 0 4px 6px rgba(0,0,0,0.3); display:none;";
    
    endRoundBtn.onclick = () => {
        console.log("⚠️ [FRONTEND] END ROUND BUTTON WAS CLICKED!");
        let playerData = localPlayerName ? { name: localPlayerName } : null;
        
        try {
            socket.send(JSON.stringify({
                type: "END_ROUND",
                player_name: localPlayerName,
                data: playerData
            }));
            console.log("✅ [FRONTEND] End Round payload successfully sent to server:", playerData);
        } catch (error) {
            console.error("❌ [FRONTEND] FAILED to send End Round payload!", error);
        }
    };
    document.body.appendChild(endRoundBtn);
});

const originalWebSocket = window.WebSocket;
window.WebSocket = function(url, protocols) {
    const ws = new originalWebSocket(url, protocols);
    
    ws.addEventListener('open', function() {
        ws.send(JSON.stringify({ type: "CONNECT_LOBBY", code: simCode, name: simName }));
    });

    const originalSend = ws.send;
    ws.send = function(data) {
        try {
            let parsed = JSON.parse(data);
            parsed.code = simCode; 
            if (parsed.type === 'PLAYER_READY') {
                parsed.name = simName; 
            }
            originalSend.call(this, JSON.stringify(parsed));
        } catch(e) {
            originalSend.call(this, data);
        }
    };
    return ws;
};

// =========================================================
// 1. STATE & LOBBY LOGIC
// =========================================================
let selectedDeck = null;
let localPlayerName = sessionStorage.getItem('simName'); 
let isMyTurn = false; 
let currentMainState = null;
let currentOppState = null;

function getWebSocketUrl() {
    if (typeof window !== 'undefined' && window.WS_URL) {
        return window.WS_URL;
    }
    try {
        if (typeof window !== 'undefined' && window.location && window.location.search) {
            const params = new URLSearchParams(window.location.search);
            const wsParam = params.get('ws');
            if (wsParam) return wsParam;
        }
    } catch (e) {}

    const savedWs = sessionStorage.getItem('wsUrl');
    if (savedWs) return savedWs;
    if (serverWsUrl) return serverWsUrl;

    const host = (typeof window !== 'undefined' && window.location && window.location.hostname)
        ? window.location.hostname
        : '';
    const proto = (typeof window !== 'undefined' && window.location && window.location.protocol)
        ? window.location.protocol
        : '';

    if (!host || host === 'localhost' || host === '127.0.0.1' || host === '0.0.0.0' || proto === 'file:') {
        const localHost = (!host || host === '0.0.0.0') ? 'localhost' : host;
        return `ws://${localHost}:8765`;
    }
    return 'wss://ws.mohamed-server.online';
}

const socket = new WebSocket(getWebSocketUrl());

function loadDecks() {
    const grid = document.getElementById('deck-grid');
    grid.innerHTML = '<div style="grid-column: 1/-1; text-align: center; color: white; padding: 20px;">Loading decks from server...</div>';

    fetch('/api/decks')
        .then(res => res.json())
        .then(data => {
            if(data.success && data.decks) {
                populateDeckGrid(data.decks);
            } else {
                grid.innerHTML = '<div style="color: #ff4444; padding: 20px;">Failed to load decks. Check Node terminal.</div>';
            }
        })
        .catch(err => {
            console.error("[FETCH ERROR]:", err);
            grid.innerHTML = `<div style="color: #ff4444; padding: 20px;">Connection Error: ${err.message}</div>`;
        });
}

function populateDeckGrid(decks) {
    const grid = document.getElementById('deck-grid');
    if (!grid) return;
    grid.innerHTML = '';
    
    if (decks.length === 0) {
        grid.innerHTML = '<div style="grid-column: 1/-1; text-align: center; color: #ff4444; padding: 20px;">No decks found!</div>';
        return;
    }
    
    decks.forEach(deckImg => {
        const deckName = deckImg.split('.')[0]; 
        const cardDiv = document.createElement('div');
        cardDiv.className = 'deck-card';
        cardDiv.onclick = () => selectDeck(cardDiv, deckImg);
        
        cardDiv.innerHTML = `
            <img src="/images/${deckImg}" alt="${deckName}">
            <div class="deck-name">${deckName}</div>
        `;
        grid.appendChild(cardDiv);
    });
}

function selectDeck(element, deckImg) {
    document.querySelectorAll('.deck-card').forEach(c => c.classList.remove('selected'));
    element.classList.add('selected');
    selectedDeck = deckImg;
    const readyBtn = document.getElementById('ready-btn');
    if (readyBtn) readyBtn.disabled = false;
}

function submitPlayerReady() {
    localPlayerName = sessionStorage.getItem('simName');
    
    if(!selectedDeck) return;

    socket.send(JSON.stringify({
        type: "PLAYER_READY",
        name: localPlayerName,
        deck: selectedDeck
    }));

    const deckPanel = document.getElementById('deck-selection-panel');
    if (deckPanel) deckPanel.style.display = 'none';
    
    const statusMsg = document.getElementById('status-message');
    if (statusMsg) statusMsg.innerText = "Waiting for opponent to ready up...";
}

// =========================================================
// 2. WEBSOCKET CONNECTION
// =========================================================
socket.onopen = function() {
    const statusMsg = document.getElementById('status-message');
    if (statusMsg) statusMsg.innerText = "Connected. Waiting for Python Server...";
};

socket.onerror = function(error) {
    const statusMsg = document.getElementById('status-message');
    if (statusMsg) {
        statusMsg.style.color = "#ff4444"; 
        statusMsg.innerText = "Connection Error! Cannot reach Python Game Server. Check browser console (F12).";
    }
};

let actionErrorTimer = null;

function showStatusAlert(message, isInfo = false) {
    const text = message || "Action could not be completed.";
    if (isInfo) {
        console.log("[GAME_STATUS]", text);
    } else {
        console.warn("[ACTION_ERROR]", text);
    }

    let banner = document.getElementById('action-error-banner');
    if (!banner && document.body) {
        banner = document.createElement('div');
        banner.id = 'action-error-banner';
        banner.setAttribute('role', 'status');
        banner.style.cssText = "position:fixed; top:16px; left:50%; transform:translateX(-50%); z-index:100000; background:#b32d2e; color:#fff; padding:10px 20px; border-radius:8px; border:1px solid #ff6b6b; font-weight:bold; font-size:14px; box-shadow:0 6px 20px rgba(0,0,0,0.6); pointer-events:none; transition:opacity 0.2s;";
        document.body.appendChild(banner);
    }

    if (banner) {
        banner.style.background = isInfo ? '#0f3460' : '#b32d2e';
        banner.style.borderColor = isInfo ? '#4cd137' : '#ff6b6b';
        banner.innerText = text;
        banner.style.display = 'block';
        banner.style.opacity = '1';
        if (actionErrorTimer) clearTimeout(actionErrorTimer);
        actionErrorTimer = setTimeout(() => {
            banner.style.opacity = '0';
            banner.style.display = 'none';
        }, 3500);
    }
}

socket.onmessage = function(event) {
    const msg = JSON.parse(event.data);
    
    switch(msg.type) {
        case "ACTION_ERROR": {
            const errMsg = (msg.data && msg.data.message)
                ? msg.data.message
                : (typeof msg.data === 'string' ? msg.data : "Action failed.");
            showStatusAlert(errMsg, false);
            break;
        }

        case "ERROR": {
            const errMsg = (typeof msg.data === 'string')
                ? msg.data
                : (msg.data && msg.data.message ? msg.data.message : "An error occurred.");
            showStatusAlert(errMsg, false);
            break;
        }

        case "WAITING": {
            const statusMsg = document.getElementById('status-message');
            const waitText = (msg.data && msg.data.message) ? msg.data.message : "Waiting for Player 2 to join...";
            if (statusMsg) {
                statusMsg.style.display = 'block';
                statusMsg.innerText = waitText;
            }
            break;
        }

        case "ATTACK_RESOLVED": {
            const d = msg.data || {};
            if (d.winner) {
                showStatusAlert(`Game Over! ${d.winner} wins the match!`, true);
            } else if (d.target_destroyed) {
                showStatusAlert(`${d.attacker_name || 'Attacker'} KO'd ${d.target_name || 'target'}!`, true);
            } else if (d.damage_dealt > 0) {
                showStatusAlert(`${d.attacker_name || 'Attacker'} dealt ${d.damage_dealt} damage to ${d.target_name || 'Leader'}!`, true);
            } else {
                showStatusAlert(`${d.attacker_name || 'Attacker'} attacked ${d.target_name || 'target'} (blocked / insufficient power).`, true);
            }
            break;
        }

        case "DON_ATTACHED": {
            const d = msg.data || {};
            console.log(`[FRONTEND] Attached ${d.amount || 1} DON!! to ${d.card_id}`);
            break;
        }

        case "STAGE_EFFECT_USED": {
            const d = msg.data || {};
            showStatusAlert(`Activated stage effect: ${d.stage_name || 'Stage'}`, true);
            break;
        }

        case "CHOOSE_DECK":
            const msgEl = document.getElementById('status-message');
            if (msgEl) msgEl.innerText = "Opponent found! Choose your deck.";
            
            const deckPanel = document.getElementById('deck-selection-panel');
            if (deckPanel) deckPanel.style.display = 'flex';
            
            const oldNameInput = document.getElementById('player-name-input');
            if (oldNameInput) oldNameInput.style.display = 'none';

            loadDecks();
            break;

        case "PLAY_CARD_RESPONSE": {
            const payloadData = msg.data || msg;
            const playedCardId = payloadData.card_id;
            const playerWhoPlayed = payloadData.player_name;
            const zone = payloadData.zone || 'character';
            const cardInfo = payloadData.card || payloadData;

            if (!playedCardId) break;

            const cardElement = document.querySelector(`.card-wrapper[data-id='${playedCardId}']`);
            const targetBoard = (playerWhoPlayed === localPlayerName) ? '#main' : '#opponent';
            const targetPlayerId = (playerWhoPlayed === localPlayerName) ? 'main' : 'opponent';
            const isActionableForMe = (playerWhoPlayed === localPlayerName);

            if (zone === 'trash') {
                if (cardElement) {
                    cardElement.remove();
                }
                const trashArea = document.querySelector(`${targetBoard} .trash`);
                const currentCount = trashArea ? (Number(trashArea.dataset.count) || 0) + 1 : 1;
                setTrash(currentCount, cardInfo ? cardInfo.img : null, targetPlayerId);
                break;
            }

            const zoneSelector = (zone === 'stage') ? `${targetBoard} .stage` : `${targetBoard} .character`;
            const targetArea = document.querySelector(zoneSelector);

            if (cardElement && targetArea) {
                if (zone === 'stage') {
                    const label = targetArea.querySelector('.slot-label');
                    targetArea.innerHTML = '';
                    if (label) targetArea.appendChild(label);
                }

                targetArea.appendChild(cardElement);

                const imgContainer = cardElement.querySelector('.card-img-container');
                if (imgContainer) {
                    imgContainer.classList.toggle('tapped', Boolean(cardInfo && cardInfo.is_tapped));
                }

                const imgNode = cardElement.querySelector('img');
                const realImg = cardInfo ? cardInfo.img : null;
                if (imgNode && realImg) {
                    imgNode.src = getImagePath(realImg);
                    imgNode.onerror = () => handleImageError(imgNode, realImg);
                }

                let rawSrc = realImg || (imgNode ? imgNode.getAttribute('src').split('?')[0] : '');
                if (rawSrc && rawSrc.startsWith(window.location.origin)) {
                    rawSrc = rawSrc.replace(window.location.origin, '');
                }

                if (zone === 'character') {
                    const cCost = cardInfo ? cardInfo.cost : undefined;
                    const cPow = cardInfo ? cardInfo.power : undefined;
                    const cDon = cardInfo ? cardInfo.nb_don : undefined;

                    if (cCost !== undefined && cCost !== null && cCost !== "") {
                        let statsDiv = cardElement.querySelector('.card-stats');
                        if (!statsDiv) {
                            statsDiv = document.createElement('div');
                            statsDiv.className = 'card-stats';
                            cardElement.appendChild(statsDiv);
                        }
                        statsDiv.innerHTML = "C:" + cCost + " | P:" + (cPow || 0) + " | DONx" + (cDon || 0);
                    }
                } else if (zone === 'stage') {
                    const existingStats = cardElement.querySelector('.card-stats');
                    if (existingStats) existingStats.remove();
                }

                const cardLoc = zone;
                const cardType = (cardInfo && cardInfo.type) ? cardInfo.type : zone;
                cardElement.onclick = () => openModal(rawSrc, isActionableForMe, cardLoc, cardType, playedCardId);
            }
            break;
        }

        case "GAME_START":

        case "BOARD_UPDATE":
            const lobbyUI = document.getElementById('lobby-ui');
            if (lobbyUI) lobbyUI.style.display = 'none';
            
            const gameUI = document.getElementById('game-ui');
            if (gameUI) gameUI.style.display = 'flex';
            
            const sMsg = document.getElementById('status-message');
            if (sMsg) sMsg.style.display = 'none';

            try {
                const playerData = msg.data || msg.payload || msg.players || (Array.isArray(msg) ? msg : null);
                if (!playerData || !Array.isArray(playerData)) throw new Error("Could not find the player array from Python.");

                let mainPlayer = playerData.find(p => p.name === localPlayerName);
                let opponent = playerData.find(p => p.name !== localPlayerName);

                if (!mainPlayer || !opponent) {
                    mainPlayer = playerData[0];
                    opponent = playerData[1];
                }

                buildBoard(mainPlayer, opponent);

            } catch (error) {
                console.error("[FRONTEND CRASH]", error);
            }
            break;
        
        case "END_ROUND_END":
            console.log("⚠️ [FRONTEND] RECEIVED END_ROUND_END FROM SERVER!", msg);
            
            const status = msg.data?.STATUS || msg.STATUS;
            const activePlayer = msg.data?.active_player || msg.active_player;
            
            if (status === "OK" && activePlayer) {
                isMyTurn = (activePlayer === localPlayerName);
                
                const mNameEl = document.getElementById('main-name');
                const oNameEl = document.getElementById('opp-name');
                
                if (mNameEl) {
                    mNameEl.style.color = isMyTurn ? "#FFD700" : "#FFFFFF";
                    mNameEl.style.fontWeight = isMyTurn ? "bold" : "normal";
                }
                if (oNameEl) {
                    oNameEl.style.color = !isMyTurn ? "#FFD700" : "#FFFFFF";
                    oNameEl.style.fontWeight = !isMyTurn ? "bold" : "normal";
                }

                const endBtn = document.getElementById('end-round-btn');
                if (endBtn) {
                    endBtn.style.display = isMyTurn ? 'block' : 'none';
                }

                console.log(`✅ [FRONTEND] UI Updated! It is now ${activePlayer}'s turn. isMyTurn: ${isMyTurn}`);
            } else {
                console.warn("❌ [FRONTEND] Received malformed END_ROUND_END payload.");
            }
            break;
    }
};

// =========================================================
// 3. UI RENDERING LOGIC
// =========================================================
function getImagePath(imgName) {
    if (!imgName) return '';
    const basePath = imgName.startsWith('/images/') ? imgName : '/images/' + imgName;
    return basePath + "?t=" + new Date().getTime(); 
}

function handleImageError(imgElement, originalSrc) {
    imgElement.style.opacity = '1';
    imgElement.style.border = '2px solid #ff4444'; 
    imgElement.style.backgroundColor = '#4a0000';
}

function handleCardAction(actionName, cardId, extra = {}) {
    document.getElementById('card-modal').style.display = 'none';
    socket.send(JSON.stringify({
        type: "CARD_ACTION",
        action: actionName,
        card_id: cardId,
        player_name: localPlayerName,
        ...extra
    }));
}

function openModal(imgSrc, isActionable, location = null, type = null, cardId = null) {
    const modal = document.getElementById('card-modal');
    const modalImg = document.getElementById('modal-img');
    const actionBtns = document.getElementById('modal-actions-container');

    modalImg.src = getImagePath(imgSrc);
    
    const activeTurn = (isMyTurn === true || String(isMyTurn).toLowerCase() === 'true');
    
    actionBtns.innerHTML = '';
    
    if (isActionable && activeTurn) {
        if (location === 'hand') {
            let lowerType = String(type || '').toLowerCase();
            console.log(lowerType+"////////////"+location)
            if (lowerType.includes('character')) {
                actionBtns.innerHTML += `<button onclick="handleCardAction('PLAY_CHARACTER', '${cardId}')">Play Character</button>`;
            } else if (lowerType.includes('event')) {
                actionBtns.innerHTML += `<button onclick="handleCardAction('USE_EVENT', '${cardId}')">Use Event</button>`;
            } else if (lowerType.includes('stage')) {
                actionBtns.innerHTML += `<button onclick="handleCardAction('PLAY_STAGE', '${cardId}')">Play Stage</button>`;
            } else {
                actionBtns.innerHTML += `<button onclick="handleCardAction('PLAY_CARD', '${cardId}')">Play Card</button>`;
            }
            actionBtns.innerHTML += `<button onclick="handleCardAction('TRASH_CARD', '${cardId}')">Trash</button>`;
        }
        else if (location === 'character' || location === 'leader') {
            actionBtns.innerHTML += `<button onclick="handleCardAction('TOGGLE_REST', '${cardId}')">Rest / Set Active</button>`;
            actionBtns.innerHTML += `<button onclick="handleCardAction('ATTACH_DON', '${cardId}', { amount: 1 })">Attach DON!! (+1000)</button>`;

            const oppLeaderId = currentOppState && currentOppState.leader ? currentOppState.leader.id : null;
            if (oppLeaderId) {
                actionBtns.innerHTML += `<button onclick="handleCardAction('ATTACK', '${cardId}', { target_id: '${oppLeaderId}' })">Attack Opponent Leader</button>`;
            } else {
                actionBtns.innerHTML += `<button onclick="handleCardAction('ATTACK', '${cardId}')">Attack</button>`;
            }

            const restedOppChars = (currentOppState && Array.isArray(currentOppState.characters))
                ? currentOppState.characters.filter(c => c.is_tapped)
                : [];
            restedOppChars.forEach((oppChar, idx) => {
                actionBtns.innerHTML += `<button onclick="handleCardAction('ATTACK', '${cardId}', { target_id: '${oppChar.id}' })">Attack Rested Char #${idx + 1} (P:${oppChar.power})</button>`;
            });

            if (location === 'character') {
                actionBtns.innerHTML += `<button onclick="handleCardAction('TRASH_CARD', '${cardId}')">Trash</button>`;
            }
        }
        else if (location === 'cost') {
            if (currentMainState && currentMainState.leader && currentMainState.leader.id) {
                actionBtns.innerHTML += `<button onclick="handleCardAction('ATTACH_DON', '${currentMainState.leader.id}', { amount: 1 })">Attach DON!! to Leader</button>`;
            }
            const myChars = (currentMainState && Array.isArray(currentMainState.characters))
                ? currentMainState.characters
                : [];
            myChars.forEach((ch, idx) => {
                actionBtns.innerHTML += `<button onclick="handleCardAction('ATTACH_DON', '${ch.id}', { amount: 1 })">Attach DON!! to Char #${idx + 1} (P:${ch.power})</button>`;
            });
        }
        else if (location === 'stage') {
            actionBtns.innerHTML += `<button onclick="handleCardAction('TOGGLE_REST', '${cardId}')">Rest / Set Active</button>`;
            actionBtns.innerHTML += `<button onclick="handleCardAction('USE_STAGE_EFFECT', '${cardId}')">Use Effect</button>`;
            actionBtns.innerHTML += `<button onclick="handleCardAction('TRASH_CARD', '${cardId}')">Trash</button>`;
        }
        else {
            actionBtns.innerHTML += `<button>Default Action</button>`;
        }
        
        actionBtns.style.display = 'flex';
    } else {
        actionBtns.style.display = 'none';
    }
    
    modal.style.display = 'flex';
}

function closeModal(e) {
    if (e.target.id === 'card-modal') {
        document.getElementById('card-modal').style.display = 'none';
    }
}

function createCardNode(imgSrc, isTapped, statsText = null, isActionable = false, cardId = null, location = null, type = null) {
    const wrapper = document.createElement('div');
    wrapper.className = 'card-wrapper';
    
    if (cardId !== null && cardId !== undefined) {
        wrapper.dataset.id = cardId;
    }

    wrapper.onclick = () => openModal(imgSrc, isActionable, location, type, cardId);

    const imgContainer = document.createElement('div');
    imgContainer.className = 'card-img-container';
    if (isTapped) imgContainer.classList.add('tapped');

    const img = document.createElement('img');
    img.src = getImagePath(imgSrc); 
    img.onerror = () => handleImageError(img, imgSrc);

    imgContainer.appendChild(img);
    wrapper.appendChild(imgContainer);

    if (statsText) {
        const stats = document.createElement('div');
        stats.className = 'card-stats';
        stats.innerHTML = statsText;
        wrapper.appendChild(stats);
    }
    return wrapper;
}

function renderDon(donArray, playerId, donImg) {
    const costArea = document.querySelector("#" + playerId + " .cost");
    if (!costArea) return;
    const label = costArea.querySelector('.slot-label');
    costArea.innerHTML = '';
    if(label) costArea.appendChild(label);
    
    if (!Array.isArray(donArray) || donArray.length !== 3) return;

    const usableX = donArray[0];
    const tappedY = donArray[1];
    const deckZ = donArray[2];

    for (let i = 0; i < usableX; i++) {
        const isActionable = (playerId === 'main');
        const card = createCardNode(donImg, false, null, isActionable, null, 'cost', 'don');
        const imgContainer = card.querySelector('.card-img-container');
        if (imgContainer) imgContainer.style.transform = 'rotate(0deg)';
        card.style.margin = '0'; 
        if (i === usableX - 1 && tappedY > 0) {
            card.style.marginRight = '25px';
        }
        costArea.appendChild(card);
    }

    for (let i = 0; i < tappedY; i++) {
        const card = createCardNode(donImg, true, null, false, null, 'cost', 'don');
        const imgContainer = card.querySelector('.card-img-container');
        if (imgContainer) imgContainer.style.transform = 'rotate(0deg)';
        card.style.margin = '0'; 
        costArea.appendChild(card);
    }
}

function renderLife(count, playerId, lifeImg) {
    const lifeArea = document.querySelector("#" + playerId + " .life");
    if (!lifeArea) return;
    const label = lifeArea.querySelector('.slot-label');
    lifeArea.innerHTML = '';
    if(label) lifeArea.appendChild(label);

    const safeCount = Number(count) || 0;
    for (let i = 0; i < safeCount; i++) {
        const cardDiv = document.createElement('div');
        cardDiv.className = 'life-card-wrapper';
        cardDiv.onclick = () => openModal(lifeImg, false, 'life', 'card');

        const img = document.createElement('img');
        img.src = getImagePath(lifeImg);
        img.onerror = () => handleImageError(img, lifeImg);

        cardDiv.appendChild(img);
        lifeArea.appendChild(cardDiv);
    }
}

function setLeader(leaderData, playerId) {
    const leaderArea = document.querySelector("#" + playerId + " .leader");
    if (!leaderArea) return;
    const label = leaderArea.querySelector('.slot-label');
    leaderArea.innerHTML = '';
    if(label) leaderArea.appendChild(label);

    if (leaderData && leaderData.img && leaderData.img !== "") {
        const stats = "PWR: " + leaderData.power;
        const isActionable = (playerId === 'main');
        leaderArea.appendChild(createCardNode(leaderData.img, Boolean(leaderData.is_tapped), stats, isActionable, leaderData.id, 'leader', 'leader'));
    }
}

function setStage(stageData, playerId) {
    const stageArea = document.querySelector("#" + playerId + " .stage");
    if (!stageArea) return;
    const label = stageArea.querySelector('.slot-label');
    stageArea.innerHTML = '';
    if(label) stageArea.appendChild(label);

    let imagePath = typeof stageData === 'string' ? stageData : (stageData?.img || "");
    let stageId = (typeof stageData === 'object' && stageData !== null) ? stageData.id : null;
    let stageTapped = (typeof stageData === 'object' && stageData !== null) ? Boolean(stageData.is_tapped) : false;

    if (imagePath && imagePath !== "") {
        const isActionable = (playerId === 'main');
        stageArea.appendChild(createCardNode(imagePath, stageTapped, null, isActionable, stageId, 'stage', 'stage'));
    }
}

function setTrash(trashCount, trashTopImg, playerId) {
    const trashArea = document.querySelector("#" + playerId + " .trash");
    if (!trashArea) return;
    const label = trashArea.querySelector('.slot-label');
    trashArea.innerHTML = '';
    if (label) trashArea.appendChild(label);

    const safeCount = Number(trashCount) || 0;
    trashArea.dataset.count = String(safeCount);

    if (safeCount > 0) {
        const stats = "Trash: " + safeCount;
        if (trashTopImg) {
            trashArea.appendChild(createCardNode(trashTopImg, false, stats, false, null, 'trash', 'trash'));
        } else {
            const countBadge = document.createElement('div');
            countBadge.className = 'card-stats';
            countBadge.innerText = stats;
            trashArea.appendChild(countBadge);
        }
    }
}

function setCharacterArea(charactersData, playerId) {
    const charArea = document.querySelector("#" + playerId + " .character");
    if (!charArea) return;
    const label = charArea.querySelector('.slot-label');
    charArea.innerHTML = '';
    if(label) charArea.appendChild(label);

    if (!charactersData) return;

    charactersData.forEach(char => {
        let loc = char.location || 'character';
        let typ = char.type || 'character';
        
        if(loc === 'character') {
            const stats = "C:" + char.cost + " | P:" + char.power + " | DONx" + char.nb_don;
            const isActionable = (playerId === 'main'); 
            charArea.appendChild(createCardNode(char.img, Boolean(char.is_tapped), stats, isActionable, char.id, loc, typ));
        }
    });
}

function setDeck(playerId, deckImg) {
    const deckArea = document.querySelector("#" + playerId + " .deck");
    if (!deckArea) return;
    const label = deckArea.querySelector('.slot-label');
    deckArea.innerHTML = '';
    if(label) deckArea.appendChild(label);

    const img = document.createElement('img');
    img.src = getImagePath(deckImg);
    img.onerror = () => handleImageError(img, deckImg);
    
    img.onclick = () => openModal(deckImg, false, 'deck', 'card');
    deckArea.appendChild(img);
}

function setHand(handData, playerId, isOpponent, cardBackImg) {
    const handArea = document.querySelector("#" + playerId + "-hand");
    if (!handArea) return;
    const label = handArea.querySelector('.slot-label');
    handArea.innerHTML = '';
    if(label) handArea.appendChild(label);

    if (!handData) return;

    handData.forEach(card => {
        let loc = card.location || 'hand';
        let typ = card.type || 'card';
        
        if (isOpponent) {
            let node = createCardNode(cardBackImg, false, null, false, card.id, loc, 'card');
            handArea.appendChild(node);
        } else {
            const stats = "C:" + card.cost + " | P:" + card.power + " | DONx" + card.nb_don;
            handArea.appendChild(createCardNode(card.img, Boolean(card.is_tapped), stats, true, card.id, loc, typ));
        }
    });
}

function buildBoard(mainData, oppData) {
    currentMainState = mainData;
    currentOppState = oppData;

    const mainNameEl = document.getElementById('main-name');
    const oppNameEl = document.getElementById('opp-name');

    isMyTurn = (mainData.is_active === true || String(mainData.is_active).toLowerCase() === 'true');

    const endBtn = document.getElementById('end-round-btn');
    if (endBtn) {
        endBtn.style.display = isMyTurn ? 'block' : 'none';
    }

    if (mainNameEl) mainNameEl.innerText = "You";
    if (oppNameEl) oppNameEl.innerText = "Opponent";

    const isMainActive = (mainData.is_active === true || String(mainData.is_active).toLowerCase() === 'true');
    const isOppActive = (oppData.is_active === true || String(oppData.is_active).toLowerCase() === 'true');

    if (mainNameEl) {
        mainNameEl.style.color = isMainActive ? "#FFD700" : "#FFFFFF";
        mainNameEl.style.fontWeight = isMainActive ? "bold" : "normal";
    }
    if (oppNameEl) {
        oppNameEl.style.color = isOppActive ? "#FFD700" : "#FFFFFF";
        oppNameEl.style.fontWeight = isOppActive ? "bold" : "normal";
    }

    setLeader(mainData.leader, 'main');
    setStage(mainData.stageImg, 'main');
    setTrash(mainData.trashCount, mainData.trashTopImg, 'main');
    setDeck('main', mainData.cardBackImg);
    renderDon(mainData.donCards, 'main', mainData.donImg);
    renderLife(mainData.lifeCount, 'main', mainData.cardBackImg);
    setCharacterArea(mainData.characters, 'main');
    setHand(mainData.hand, 'main', false, mainData.cardBackImg);

    setLeader(oppData.leader, 'opponent');
    setStage(oppData.stageImg, 'opponent');
    setTrash(oppData.trashCount, oppData.trashTopImg, 'opponent');
    setDeck('opponent', oppData.cardBackImg);
    renderDon(oppData.donCards, 'opponent', oppData.donImg);
    renderLife(oppData.lifeCount, 'opponent', oppData.cardBackImg);
    setCharacterArea(oppData.characters, 'opponent');
    setHand(oppData.hand, 'opponent', true, oppData.cardBackImg);
}
