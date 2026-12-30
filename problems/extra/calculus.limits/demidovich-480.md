+++
id = "demidovich-480"
source = "demidovich"
number = 480
topics = ["calculus"]
subtopics = ["calculus.limits"]
difficulty = 2
key_idea = "Замена t = 1 - x: тангенс превращается в котангенс"
has_answer = true
has_solution = true
url = "https://bank-zadach.ru/student/collections/demidovich/task/480"
+++

## Условие

Найдите предел
$$\lim_{x\to1}(1-x)\operatorname{tg}\frac{\pi x}{2}.$$

## Ответ

$\dfrac2\pi$

## Решение

Пусть $t=1-x\to0$. Тогда $\operatorname{tg}\frac{\pi x}2=\operatorname{ctg}\frac{\pi t}2$ и $$t\operatorname{ctg}\frac{\pi t}2=\frac2\pi\cdot\frac{\pi t/2}{\operatorname{tg}(\pi t/2)}\to\frac2\pi.$$
