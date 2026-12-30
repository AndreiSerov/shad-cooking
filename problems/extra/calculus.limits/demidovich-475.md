+++
id = "demidovich-475"
source = "demidovich"
number = 475
topics = ["calculus"]
subtopics = ["calculus.limits"]
difficulty = 1
key_idea = "tg x - sin x = tg x (1 - cos x) ~ x^3/2"
has_answer = true
has_solution = true
url = "https://bank-zadach.ru/student/collections/demidovich/task/475"
+++

## Условие

Найдите предел
$$\lim_{x\to0}\frac{\operatorname{tg}x-\sin x}{\sin^3x}.$$

## Ответ

$\dfrac12$

## Решение

$\operatorname{tg}x-\sin x=\operatorname{tg}x\,(1-\cos x)$, поэтому $$\frac{\operatorname{tg}x-\sin x}{\sin^3x}=\frac{1}{\cos x}\cdot\frac{1-\cos x}{x^2}\cdot\frac{x^2}{\sin^2x}\to1\cdot\frac12\cdot1=\frac12.$$
