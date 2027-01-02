# NEO · Retoma de uma avaliação M68K

Numa avaliação LSR.W #1 de 600 casos em blocos de 20, uma interrupção após o caso 149 deixa sete blocos completos. Validar o prefixo e repetir o bloco incompleto reduziu o trabalho sintético de 749 para 609 avaliações, com o mesmo resultado final. Fixar a ordem, a revisão, os artefactos e o método antes da execução. Uma lacuna invalida a sequência e um prefixo parcial não recebe pontuação global.

## Reprodução

```sh
python3 -B -m unittest discover
cc -std=c11 -O2 -Wall -Wextra -Werror lsr_reference.c -o ref
./ref | python3 -B bench_lsr_resume.py
```

O ensaio compara uma regra constante com o bit 0 verificado em C. Os três percursos usam a mesma ordem e as mesmas previsões. A execução sem interrupções requer 600 casos. A retoma repete os nove casos sem registo concluído. A redução de 140 avaliações mede trabalho sintético numa interrupção específica. Não mede latência, inferência nem aprendizagem.

## Contrato de utilização em staging

Construir o plano com resumos previamente verificados do relatório, pesos e configuração do adaptador, lista ordenada de operandos, revisão do modelo e método. Incluir no método a identidade dos exemplos e exclusões, código, parâmetros, tamanho dos lotes e percurso. Revalidar o plano antes de cada chamada. O chamador verifica recursos, licença, proveniência e exclusão mútua. Cada chamada de advance avalia no máximo um bloco e entrega um registo de contagens ao publicador. Este deve escrever atomicamente sem substituir ficheiros e devolver o controlo apenas após confirmar a leitura. Se houver erro, reler os registos e validar a cadeia antes de continuar.

Usar um diretório exclusivo por plano e ler todos os blocos por índice, sem omitir ficheiros inválidos. Conservar o último resumo confirmado separadamente e passá-lo em anchor ao retomar. Sem essa referência, a perda do último bloco pode parecer um prefixo válido. Os resumos verificam consistência interna. Não autenticam a origem. O diagnóstico fica separado da avaliação ampla por famílias e não autoriza treino ou promoção. Reverter este commit retira apenas o código experimental, testes e documentação.
