+++
id = "demidovich-544"
source = "demidovich"
number = 544
topics = ["calculus"]
subtopics = ["calculus.limits"]
difficulty = 2
key_idea = "Прологарифмировать; x + e^x - 1 ~ 2x"
has_answer = true
has_solution = true
url = "https://bank-zadach.ru/student/collections/demidovich/task/544"
+++

## Условие

Найдите предел
$$\lim_{x\to0}(x+e^x)^{1/x}.$$

## Ответ

$e^2$

## Решение

$$\frac{\ln(x+e^x)}{x}=\frac{\ln(1+u)}{u}\cdot\frac{u}{x},\qquad u=x+e^x-1\to0,\qquad\frac ux=1+\frac{e^x-1}{x}\to2.$$ Значит, предел равен $e^2$.
