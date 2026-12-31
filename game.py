from classes import *
import json
import asyncio
import websockets
import get_premad_deck as gpd

# Global lobby registry
lobbies = {}


async def send_action_error(websocket, message):
    """Emits a structured ACTION_ERROR event to the requesting client."""
    await websocket.send(json.dumps({
        "type": "ACTION_ERROR",
        "data": {"message": message}
    }))


def _get_play_failure_reason(player: Player, card_id, expected_category: str = None, check_char_limit: bool = False) -> str:
    if check_char_limit and len(player.character_area) >= 5:
        return "Character area is full (max 5)."
    card_uuid = player._parse_card_id(card_id)
    if card_uuid is None or card_uuid not in player.hand:
        return "Card not found in hand."
    card = player.hand[card_uuid]
    if expected_category and (card.category or "").lower() != expected_category.lower():
        return f"Card '{card.name}' is a {card.category}, not a {expected_category}."
    cost = card.current_cost if card.current_cost is not None else 0
    if cost > player.don_deck[0]:
        return f"Not enough DON! (Need {cost}, have {player.don_deck[0]})."
    return "Action could not be completed."


async def handler(websocket, game_factory=Game, on_match_ready=None, lobby_registry=None):
    print("\n[PYTHON] --- NEW CONNECTION DETECTED! ---")
    registry = lobbies if lobby_registry is None else lobby_registry
    current_match: Game = None

    try:
        # 1. Immediately tell the connected client to choose a deck
        await websocket.send(json.dumps({
            "type": "CHOOSE_DECK"
        }))

        # 2. Listen for incoming moves from the frontend JS
        async for message in websocket:
            try:
                action = json.loads(message)
            except json.JSONDecodeError:
                await send_action_error(websocket, "Invalid JSON payload.")
                continue

            # Identify the specific lobby code provided by JS
            code = action.get("code", "DEFAULT")
            if code not in registry:
                registry[code] = game_factory()

            current_match = registry[code]
            current_match.connected_clients.add(websocket)

            msg_type = action.get("type")

            if msg_type == "CONNECT_LOBBY":
                if action.get("name"):
                    current_match.client_players[websocket] = action["name"]
                print(f"[PYTHON] Client joined lobby {code}.")
                continue

            if msg_type == "PLAYER_READY":
                player_name = action.get("name", "Unknown")
                current_match.client_players[websocket] = player_name

                if any(p.name == player_name for p in current_match.players):
                    await send_action_error(websocket, "Player is already ready in this lobby.")
                    continue

                if len(current_match.players) >= 2:
                    await send_action_error(websocket, "Lobby already has two players.")
                    continue

                deck_code = (action.get("deck") or "")[:5]
                print(f"[PYTHON] Player {player_name} is ready with deck {deck_code} in lobby {code}!")

                try:
                    deck_cards = gpd.main(deck_code)
                except Exception as e:
                    await send_action_error(websocket, f"Failed to load deck '{deck_code}': {e}")
                    continue

                current_match.players.append(Player(player_name, deck_cards))

                if len(current_match.players) == 1:
                    await websocket.send(json.dumps({
                        "type": "WAITING",
                        "data": {"message": "Waiting for Player 2 to join..."}
                    }))
                elif len(current_match.players) == 2:
                    if on_match_ready is not None:
                        on_match_ready(current_match)
                    else:
                        first_player = current_match.players[current_match.active_player_index]
                        first_player.start_new_turn(current_match.turn_number)
                    await current_match.broadcast_board_update("GAME_START")

            elif msg_type == "DECLARE_ATTACK":
                if len(current_match.players) < 2:
                    await send_action_error(websocket, "Match has not started yet.")
                    continue

                active_player = current_match.players[current_match.active_player_index]
                requester = action.get("player_name") or current_match.client_players.get(websocket)
                if requester != active_player.name:
                    await send_action_error(websocket, "It is not your turn.")
                    continue

                ok, result = await current_match.execute_attack(action.get("attacker"), action.get("target"))
                if not ok:
                    await send_action_error(websocket, result)

            elif msg_type == "CARD_ACTION":
                if len(current_match.players) < 2:
                    await send_action_error(websocket, "Match has not started yet.")
                    continue

                active_player = current_match.players[current_match.active_player_index]
                if action.get("player_name") != active_player.name:
                    await send_action_error(websocket, "It is not your turn.")
                    continue

                action_type = action.get("action")
                card_id = action.get("card_id")

                # Resolve generic PLAY_CARD by inspecting card category in hand
                if action_type == "PLAY_CARD":
                    card_uuid = active_player._parse_card_id(card_id)
                    hand_card = active_player.hand.get(card_uuid) if card_uuid else None
                    cat = (hand_card.category or "").lower() if hand_card else ""
                    if "stage" in cat:
                        action_type = "PLAY_STAGE"
                    elif "event" in cat:
                        action_type = "USE_EVENT"
                    else:
                        action_type = "PLAY_CHARACTER"

                if action_type == "PLAY_CHARACTER":
                    print(f"Player {active_player.name} wants to PLAY_CHARACTER on {card_id}")
                    if active_player.play_character(card_id):
                        card_uuid = active_player._parse_card_id(card_id)
                        played_card = active_player.character_area.get(card_uuid)
                        await current_match.broadcast_event("PLAY_CARD_RESPONSE", {
                            "card_id": str(card_uuid),
                            "player_name": active_player.name,
                            "zone": "character",
                            "card": current_match.serialize_card(played_card, "character") if played_card else None,
                        })
                        await current_match.broadcast_board_update("BOARD_UPDATE")
                    else:
                        await send_action_error(
                            websocket,
                            _get_play_failure_reason(
                                active_player, card_id, expected_category="Character", check_char_limit=True
                            )
                        )

                elif action_type == "PLAY_STAGE":
                    print(f"Player {active_player.name} wants to PLAY_STAGE on {card_id}")
                    if active_player.play_stage(card_id):
                        played_card = active_player.stage_area
                        await current_match.broadcast_event("PLAY_CARD_RESPONSE", {
                            "card_id": str(played_card.id) if played_card else str(card_id),
                            "player_name": active_player.name,
                            "zone": "stage",
                            "card": current_match.serialize_card(played_card, "stage") if played_card else None,
                        })
                        await current_match.broadcast_board_update("BOARD_UPDATE")
                    else:
                        await send_action_error(
                            websocket,
                            _get_play_failure_reason(active_player, card_id, expected_category="Stage")
                        )

                elif action_type == "USE_EVENT":
                    print(f"Player {active_player.name} wants to USE_EVENT on {card_id}")
                    if active_player.use_event(card_id):
                        used_card = active_player.trash[-1] if active_player.trash else None
                        await current_match.broadcast_event("PLAY_CARD_RESPONSE", {
                            "card_id": str(used_card.id) if used_card else str(card_id),
                            "player_name": active_player.name,
                            "zone": "trash",
                            "card": current_match.serialize_card(used_card, "trash") if used_card else None,
                        })
                        await current_match.broadcast_board_update("BOARD_UPDATE")
                    else:
                        await send_action_error(
                            websocket,
                            _get_play_failure_reason(active_player, card_id, expected_category="Event")
                        )

                elif action_type == "TRASH_CARD":
                    print(f"Player {active_player.name} wants to TRASH_CARD on {card_id}")
                    if active_player.trash_card(card_id):
                        trashed_card = active_player.trash[-1] if active_player.trash else None
                        await current_match.broadcast_event("PLAY_CARD_RESPONSE", {
                            "card_id": str(trashed_card.id) if trashed_card else str(card_id),
                            "player_name": active_player.name,
                            "zone": "trash",
                            "card": current_match.serialize_card(trashed_card, "trash") if trashed_card else None,
                        })
                        await current_match.broadcast_board_update("BOARD_UPDATE")
                    else:
                        await send_action_error(websocket, "Card not found or cannot be trashed.")

                elif action_type == "TOGGLE_REST":
                    print(f"Player {active_player.name} wants to TOGGLE_REST on {card_id}")
                    if active_player.toggle_rest(card_id):
                        await current_match.broadcast_board_update("BOARD_UPDATE")
                    else:
                        await send_action_error(websocket, "Card not found on board to rest/untap.")

                elif action_type == "ATTACK":
                    print(f"Player {active_player.name} wants to ATTACK with {card_id}")
                    ok, result = await current_match.execute_attack(card_id, action.get("target_id"))
                    if not ok:
                        await send_action_error(websocket, result)

                elif action_type == "ATTACH_DON":
                    amount = action.get("amount", 1)
                    print(f"Player {active_player.name} wants to ATTACH_DON ({amount}) to {card_id}")
                    ok, err = await current_match.attach_don(card_id, amount=amount)
                    if not ok:
                        await send_action_error(websocket, err)

                elif action_type == "USE_STAGE_EFFECT":
                    print(f"Player {active_player.name} wants to USE_STAGE_EFFECT on {card_id}")
                    if active_player.use_stage_effect(card_id):
                        stage = active_player.stage_area
                        await current_match.broadcast_event("STAGE_EFFECT_USED", {
                            "card_id": str(stage.id),
                            "player_name": active_player.name,
                            "stage_name": stage.name,
                            "effect": stage.effect,
                        })
                        await current_match.broadcast_board_update("BOARD_UPDATE")
                    else:
                        await send_action_error(websocket, "Stage not found or is already rested.")

                else:
                    await send_action_error(websocket, f"Unsupported card action: {action_type}")

            elif msg_type == "END_ROUND":
                print(f"\n=======================================================")
                print(f"[PYTHON] 🟠 RECEIVED END_ROUND REQUEST: {action}")
                print(f"=======================================================\n")

                if len(current_match.players) < 2:
                    await send_action_error(websocket, "Match has not started yet.")
                    continue

                active_player = current_match.players[current_match.active_player_index]
                if action.get("player_name") != active_player.name:
                    await send_action_error(websocket, "It is not your turn.")
                    continue

                try:
                    # Advance turn and switch active player
                    current_match.turn_number += 1
                    current_match.active_player_index = (current_match.active_player_index + 1) % 2
                    new_active_player = current_match.players[current_match.active_player_index]

                    # Refresh phase, DON increment, and draw
                    new_active_player.start_new_turn(current_match.turn_number)

                    print(f"[PYTHON] ✅ Turn {current_match.turn_number} started. It is now {new_active_player.name}'s turn.")

                    # Broadcast turn transition and personalized board state
                    await current_match.broadcast_event("END_ROUND_END", {
                        "STATUS": "OK",
                        "active_player": new_active_player.name,
                        "turn_number": current_match.turn_number,
                    })
                    await current_match.broadcast_board_update("BOARD_UPDATE")
                    print(f"[PYTHON] ✅ Broadcasted END_ROUND_END and personalized BOARD_UPDATE to clients.")
                except Exception as e:
                    print(f"[PYTHON] ❌ ERROR IN END_ROUND: {e}")
                    await send_action_error(websocket, f"Error ending round: {e}")

    except Exception as e:
        print(f"\n[PYTHON ERROR] Something went wrong in the handler: {e}\n")

    finally:
        if current_match:
            current_match.connected_clients.discard(websocket)
            current_match.client_players.pop(websocket, None)
        print("[PYTHON] Client disconnected.")


async def main():
    print("Starting Python Game Server on ws://0.0.0.0:8765")
    async with websockets.serve(handler, "0.0.0.0", 8765):
        await asyncio.Future()  # Run forever


if __name__ == "__main__":
    match = Game()
    asyncio.run(main())