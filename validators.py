import re
from typing import Tuple

COMMON_NAMES = {
    'miguel', 'arthur', 'heitor', 'bernardo', 'theo', 'davi', 'gabriel', 'lorenzo', 'samuel',
    'pedro', 'henrique', 'matheus', 'lucas', 'nicolas', 'rafael', 'felipe', 'joao', 'vitor',
    'alice', 'sophia', 'helena', 'valentina', 'laura', 'isabela', 'manuela', 'julia', 'heloisa',
    'maria', 'ana', 'beatriz', 'fernanda', 'carolina', 'camila', 'mariana', 'juliana', 'amanda',
    'rafael', 'fernando', 'roberto', 'carlos', 'jose', 'antonio', 'paulo', 'marcos', 'andre',
    'luiz', 'gustavo', 'bruno', 'diego', 'ricardo', 'fabio', 'rodrigo', 'leonardo', 'marcelo',
    'patricia', 'sandra', 'monica', 'debora', 'adriana', 'cristina', 'paula', 'renata', 'vanessa',
    'silva', 'santos', 'oliveira', 'souza', 'rodrigues', 'ferreira', 'alves', 'pereira', 'lima',
    'gomes', 'costa', 'ribeiro', 'martins', 'carvalho', 'rocha', 'almeida', 'nascimento', 'araujo',
    'dias', 'cardoso', 'mendes', 'barbosa', 'castro', 'pinto', 'teixeira', 'lopes', 'fernandes',
    'john', 'james', 'robert', 'michael', 'william', 'david', 'richard', 'joseph', 'thomas',
    'charles', 'christopher', 'daniel', 'matthew', 'anthony', 'mark', 'donald', 'steven', 'paul',
    'mary', 'patricia', 'jennifer', 'linda', 'elizabeth', 'barbara', 'susan', 'jessica', 'sarah',
    'karen', 'nancy', 'betty', 'margaret', 'sandra', 'ashley', 'kimberly', 'emily', 'donna',
    'smith', 'johnson', 'williams', 'brown', 'jones', 'garcia', 'miller', 'davis', 'rodriguez',
    'martinez', 'hernandez', 'lopez', 'gonzalez', 'wilson', 'anderson', 'thomas', 'taylor', 'moore'
}

def is_valid_name(name: str) -> bool:
    if not name or len(name) < 2:
        return False
    
    if any(char.isdigit() for char in name):
        return False
    
    if not re.match(r'^[a-zA-ZÀ-ÿ\s\'-]+$', name):
        return False
    
    clean_name = name.lower().strip()
    
    if clean_name in COMMON_NAMES:
        return True
    
    if len(clean_name) >= 3 and re.match(r'^[a-zA-ZÀ-ÿ]+$', clean_name.replace(' ', '').replace('-', '').replace("'", '')):
        return True
    
    return False

def validate_full_name(first_name: str, last_name: str) -> Tuple[bool, str]:
    if not is_valid_name(first_name):
        return False, "O nome fornecido não parece ser válido. Use um nome real sem números."
    
    if not is_valid_name(last_name):
        return False, "O sobrenome fornecido não parece ser válido. Use um sobrenome real sem números."
    
    return True, f"{first_name.strip()} {last_name.strip()}"

def is_valid_hashtag(hashtag: str, expected_hashtag: str) -> bool:
    if not expected_hashtag:
        return False
    
    return hashtag.lower().strip() == expected_hashtag.lower().strip()

