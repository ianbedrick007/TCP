def naive_search(textlines: list[str], search:str) -> bool:
    for line in textlines:
        if line == search:
            return True
    return False
