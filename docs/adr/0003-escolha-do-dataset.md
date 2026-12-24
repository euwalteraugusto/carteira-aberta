# ADR-0003: Dataset do projeto - Olist

**Status:** substituído pela [ADR-0007](0007-troca-para-o-novo-caged.md)

## Contexto
Precisamos de um dataset público, com várias tabelas relacionadas (para exigir joins de verdade) e métricas de negócio claras (para a semantic layer).

## Decisão
Usar o **Brazilian E-Commerce Public Dataset by Olist** (Kaggle): ~100 mil pedidos de 2016 a 2018, em 9 tabelas. O projeto usa 8 delas: `orders`, `order_items`, `order_payments`, `order_reviews`, `customers`, `sellers`, `products` e `product_category_name_translation`. A `geolocation` é descartada porque nenhuma métrica do catálogo a usa.

## Por que
- Relacional de verdade: pedido → itens → produto, vendedor, cliente, pagamento e avaliação.
- Métricas naturais para o catálogo: receita, ticket médio, frete, atraso de entrega, nota média, taxa de cancelamento.
- Dado anonimizado e público, então seguro para enviar traces ao Langfuse Cloud (ADR-0002).

## Cuidados
- A licença é Creative Commons com restrição não comercial (CC BY-NC-SA 4.0), a confirmar na página do dataset antes de publicar derivados.
- **Os CSVs não são versionados.** `scripts/download_olist.py` extrai o zip baixado manualmente ou baixa pelo Kaggle; `.gitignore` exclui `data/raw/`.
- Para desenvolver e testar sem o dado real, `scripts/generate_synthetic_olist.py` gera dados **sintéticos** no mesmo esquema. Os números sobre eles não têm significado de negócio.

## Consequências
+ Domínio conhecido: quem lê o projeto o reconhece rapidamente.
- Por ser muito usado, o dataset sozinho não diferencia o projeto; o diferencial é a camada de confiabilidade.
