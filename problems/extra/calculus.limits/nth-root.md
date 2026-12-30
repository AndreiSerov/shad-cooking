+++
id = "gen-nth-root"
source = "generated"
topics = ["calculus"]
subtopics = ["calculus.limits"]
difficulty = 1
key_idea = "Записать корень как e^{ln 5 / n} и применить (e^u - 1)/u -> 1"
has_answer = true
has_solution = true
+++

## Условие

Найдите предел
$$\lim_{n\to\infty}n\left(\sqrt[n]{5}-1\right).$$

## Ответ

$\ln 5$

## Решение

Пусть $u=\frac{\ln5}{n}\to0$. Тогда $n(\sqrt[n]5-1)=n(e^u-1)=\ln5\cdot\frac{e^u-1}{u}\to\ln5.$
