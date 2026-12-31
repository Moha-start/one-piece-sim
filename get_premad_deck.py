import warnings
import logOut as logOut
from questionary import Choice, select
from execute_sql import execute_query

original_print = print
print = logOut.PrettyPrint


def get_list_packs(flag="P"):
    command = "SELECT * FROM pack"
    if flag == "P":
        command += " WHERE label LIKE 'ST%'"
    command += " ORDER BY label;"
    return execute_query(command)


def choose_pack(data):
    if not data:
        raise ValueError("No packs available to choose from.")
    packs = []
    for value in data:
        packs.append(Choice(title=f"{value['prefix']} - {value['title']} - {value['label']}", value=value['id']))

    pack_id = select(
        "What pack do you want to see?",
        choices=packs
    ).ask()
    return pack_id


def create_pack(pack_id, strict=False):
    # Single aggregated query eliminating N+1 attribute/color/type lookups
    command = """SELECT
            C.id AS card_id,
            C.name AS card_name,
            C.pack_id,
            C.img,
            C.cost,
            C.power,
            C.counter,
            C.block_number,
            C.effect,
            C.trigger,
            C.quantity,
            R.name AS rarity_name,
            CA.name AS category_name,
            COALESCE(
                ARRAY_AGG(DISTINCT A.name) FILTER (WHERE A.name IS NOT NULL),
                '{}'
            ) AS attributes,
            COALESCE(
                ARRAY_AGG(DISTINCT CO.name) FILTER (WHERE CO.name IS NOT NULL),
                '{}'
            ) AS colors,
            COALESCE(
                ARRAY_AGG(DISTINCT T.name) FILTER (WHERE T.name IS NOT NULL),
                '{}'
            ) AS types
        FROM cards C
        JOIN rarity R ON C.rarity = R.id
        JOIN category CA ON C.category = CA.id
        LEFT JOIN attributes_cards AC ON AC.card_id = C.id
        LEFT JOIN attributes A ON A.id = AC.attributes_id
        LEFT JOIN colors_cards CC ON CC.card_id = C.id
        LEFT JOIN colors CO ON CO.id = CC.colors_id
        LEFT JOIN types_cards TC ON TC.card_id = C.id
        LEFT JOIN types T ON T.id = TC.types_id
        WHERE C.pack_id = %s
        GROUP BY
            C.id, C.name, C.pack_id, C.img, C.cost, C.power, C.counter,
            C.block_number, C.effect, C.trigger, C.quantity, R.name, CA.name
        ORDER BY C.id;"""

    liste_cards = execute_query(command, (pack_id,))
    if not liste_cards:
        raise ValueError(f"No cards found for pack_id={pack_id}.")

    # 1. Filter out parallel/alternate arts to get unique base cards
    seen_base_ids = set()
    filtered_cards = []

    for row in liste_cards:
        card = dict(row)
        base_id = card['card_id'].split('_')[0]
        if base_id in seen_base_ids:
            continue
        seen_base_ids.add(base_id)
        card['attributes'] = list(card.get('attributes') or [])
        card['colors'] = list(card.get('colors') or [])
        card['types'] = list(card.get('types') or [])
        filtered_cards.append(card)

    # 2. Separate into Leaders and Main Deck
    leaders = [c for c in filtered_cards if c['category_name'] == 'Leader']
    main_cards = [c for c in filtered_cards if c['category_name'] != 'Leader']

    final_pack = []

    # Add exactly 1 Leader
    if leaders:
        final_pack.append(dict(leaders[0]))

    # 3. Populate Main Deck using database quantities without silent round-robin padding
    main_deck = []
    for card in main_cards:
        qty = card.get('quantity')
        if not qty or qty < 1:
            warnings.warn(
                f"Card {card['card_id']} in pack_id={pack_id} has invalid quantity {qty}; skipping.",
                UserWarning,
                stacklevel=2,
            )
            continue

        for _ in range(qty):
            if len(main_deck) < 50:
                main_deck.append(dict(card))

    if len(main_deck) != 50:
        msg = (
            f"Pack {pack_id} main deck has {len(main_deck)}/50 cards based on database quantities; "
            "not padding incomplete deck."
        )
        if strict:
            raise ValueError(msg)
        warnings.warn(msg, UserWarning, stacklevel=2)

    final_pack.extend(main_deck)
    return final_pack


def get_id_by_name(name):
    command = "SELECT * FROM pack"
    command += " WHERE label LIKE %s"
    command += " ORDER BY label;"
    return execute_query(command, (name,))


def main(name=None, strict=False):
    if name is None:
        data = get_list_packs()
        pack_id = choose_pack(data)
    else:
        rows = get_id_by_name(name)
        if not rows:
            raise ValueError(f"Pack '{name}' not found in database.")
        pack_id = rows[0]['id']

    pack = create_pack(pack_id, strict=strict)
    return pack


if __name__ == "__main__":
    main()