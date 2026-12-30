+++
id = "demidovich-539"
source = "demidovich"
number = 539
topics = ["calculus"]
subtopics = ["calculus.limits"]
difficulty = 2
key_idea = "ln cos ax ~ cos ax - 1 ~ -a^2 x^2 / 2"
has_answer = true
has_solution = true
url = "https://bank-zadach.ru/student/collections/demidovich/task/539"
+++

## Условие

Найдите предел
$$\lim_{x\to0}\frac{\ln\cos ax}{\ln\cos bx}\qquad(b\ne0).$$

## Ответ

$\dfrac{a^2}{b^2}$

## Решение

При $a=0$ предел равен $0$. При $a\ne0$: $\ln\cos ax=\ln(1+(\cos ax-1))\sim\cos ax-1\sim-\frac{a^2x^2}{2}$, аналогично для $b$. Поэтому предел равен $\frac{a^2}{b^2}$.
