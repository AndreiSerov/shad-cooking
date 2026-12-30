+++
id = "gen-log-ratio"
source = "generated"
topics = ["calculus"]
subtopics = ["calculus.limits"]
difficulty = 1
key_idea = "Поделить числитель и знаменатель на ln x; константа / ln x -> 0"
has_answer = true
has_solution = true
+++

## Условие

Найдите предел
$$\lim_{x\to 0+}\frac{4+2\ln x}{1-3\ln x}.$$

## Ответ

$-\dfrac23$

## Решение

$$\frac{4+2\ln x}{1-3\ln x}=\frac{\frac4{\ln x}+2}{\frac1{\ln x}-3}\to\frac{0+2}{0-3}=-\frac23,$$ так как $\ln x\to-\infty$.
