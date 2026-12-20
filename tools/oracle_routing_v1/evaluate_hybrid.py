import json
from time import perf_counter
import semantic_v4 as s
cases=[
 ('verificar se um inteiro é primo','is_prime'),
 ('testar se um número é primo','is_prime'),
 ('verificar se uma palavra é um palíndromo','is_palindrome'),
 ('remover vogais de uma frase','remove_vowels'),
 ('eliminar elementos repetidos','remove_duplicates'),
 ('converter decimal para binário','decimal_to_binary'),
 ('calcular a mediana','median'),
 ('obter o maior divisor comum','greatest_common_divisor'),
 ('obter o maior fator primo','largest_prime_factor'),
 ('contar caracteres distintos','count_distinct_characters'),
 ('separar palavras','split_words'),
 ('calcular a área de um triângulo','triangle_area'),
 ('validar uma data','valid_date'),
 ('soma dos quadrados','sum_squares'),
 ('somar e calcular produto','sum_product'),
 ('check whether the list is sorted','is_sorted'),
 ('remove vowels from a string','remove_vowels'),
 ('find the closest elements','find_closest_elements'),
 ('filter by prefix','filter_by_prefix'),
 ('find the maximum element','max_element')]
docs=json.loads(s.INDEX.read_bytes())
def names(rows):return [d[0][1] for d in rows[:3]]
start=perf_counter()
assert names(s.lookup(docs,'is_prime',True))==['is_prime']
assert s.engine.cache_info().misses==0
print('exact_ms',round((perf_counter()-start)*1000,3))
scores=[0]*4
for i in range(0,len(cases),4):
    batch=cases[i:i+4]
    for (q,target),v in zip(batch,s.encode(['query: '+q for q,t in batch])):
        a,b=[names(s.ranked(docs,q,v,hybrid)) for hybrid in (False,True)]
        scores=[x+y for x,y in zip(scores,[a[0]==target,target in a,b[0]==target,target in b])]
        if a[0]!=b[0] or b[0]!=target:print(target,a[0],b[0])
print('baseline@1,3 hybrid@1,3',scores)
