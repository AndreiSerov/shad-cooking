+++
id = "gen-one-inf"
source = "generated"
topics = ["calculus"]
subtopics = ["calculus.limits"]
difficulty = 1
key_idea = "Прологарифмировать: показатель на ln(1+2x) ~ 2x"
has_answer = true
has_solution = true
+++

## Условие

Найдите предел
$$\lim_{x\to 0}(1+2x)^{3/x}.$$

## Ответ

$e^6$

## Решение

$$(1+2x)^{3/x}=\exp\left(\frac{3\ln(1+2x)}{x}\right),\qquad\frac{3\ln(1+2x)}{x}=6\cdot\frac{\ln(1+2x)}{2x}\to6.$$ Экспонента непрерывна, поэтому предел равен $e^6$.
