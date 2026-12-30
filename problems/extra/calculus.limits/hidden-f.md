+++
id = "gen-hidden-f"
source = "generated"
topics = ["calculus"]
subtopics = ["calculus.limits"]
difficulty = 1
key_idea = "Из условия f(x) ~ 6x, числитель ~ 4x"
has_answer = true
has_solution = true
+++

## Условие

Известно, что $\lim\limits_{x\to 0}\dfrac{f(x)}{\ln(1+2x)}=3$. Найдите $$\lim_{x\to 0}\frac{e^{4x}-1}{f(x)}.$$

## Ответ

$\dfrac23$

## Решение

$$\frac{e^{4x}-1}{f(x)}=\frac{e^{4x}-1}{4x}\cdot\frac{2x}{\ln(1+2x)}\cdot\frac{\ln(1+2x)}{f(x)}\cdot2\to1\cdot1\cdot\frac13\cdot2=\frac23.$$
