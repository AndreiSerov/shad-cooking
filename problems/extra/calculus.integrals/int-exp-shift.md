+++
id = "gen-int-exp-shift"
source = "generated"
topics = ["calculus"]
subtopics = ["calculus.integrals", "calculus.limits"]
difficulty = 1
key_idea = "Заменить e^{t^2} на 1, интеграл взять точно, ошибку оценить"
has_answer = true
has_solution = true
+++

## Условие

Найдите предел
$$\lim_{x\to 0+}\int_0^x\frac{e^{t^2}}{t+2x}\,dt.$$

## Ответ

$\ln\dfrac32$

## Решение

$$\int_0^x\frac{dt}{t+2x}=\ln 3x-\ln 2x=\ln\frac32.$$ Ошибка замены: $$0\le\int_0^x\frac{e^{t^2}-1}{t+2x}\,dt\le(e^{x^2}-1)\ln\frac32\to0.$$
