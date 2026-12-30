+++
id = "gen-int-log-sin"
source = "generated"
topics = ["calculus"]
subtopics = ["calculus.integrals", "calculus.limits"]
difficulty = 1
key_idea = "Выделить 2/x; остаток sin x / x ограничен"
has_answer = true
has_solution = true
+++

## Условие

Найдите предел
$$\lim_{\lambda\to 0+}\frac{1}{\ln\lambda}\int_\lambda^1\frac{2+\sin x}{x}\,dx.$$

## Ответ

$-2$

## Решение

$$\int_\lambda^1\frac{2+\sin x}{x}\,dx=-2\ln\lambda+\int_\lambda^1\frac{\sin x}{x}\,dx.$$ Так как $\left|\frac{\sin x}{x}\right|\le1$, второй интеграл по модулю не больше $1$ и после деления на $\ln\lambda\to-\infty$ стремится к нулю. Первое слагаемое даёт $-2$.
