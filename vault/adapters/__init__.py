"""One module per public source. Each exposes search(query, count, kind, orientation) -> list[raw dict]
and calls the network only through vault.http.get_json."""
