+++
id = "gen-product-powers"
source = "generated"
topics = ["calculus"]
subtopics = ["calculus.limits"]
difficulty = 1
key_idea = "Домножить на 1 - x: разность квадратов сворачивает произведение"
has_answer = true
has_solution = true
+++

## Условие

Пусть $|x|<1$. Найдите $$\lim_{n\to\infty}(1+x)(1+x^2)(1+x^4)\cdots\left(1+x^{2^n}\right).$$

## Ответ

$\dfrac{1}{1-x}$

## Решение

Домножим произведение $P_n$ на $1-x\ne0$ и применим $(1-a)(1+a)=1-a^2$: $$(1-x)P_n=1-x^{2^{n+1}}\to1,$$ так как $|x|<1$. Значит, $P_n\to\frac1{1-x}$.
