# Exercício 2 — agente com e sem travas

Cada linha é uma execução independente (`Runner.run`, sem sessão).
`Chamadas ao LLM` conta quantas vezes o modelo foi chamado no ciclo.

| Cenário | Pergunta | Ferramentas chamadas | Chamadas ao LLM | Saída final |
|---|---|---|---|---|
| A - sem travas (padrão) | classificar: I want my money back, please. | classificar_intencao | 2 | I’m sorry to hear that you’re looking to receive a refund. Could you please provide your order or transaction ID so I can look into it for you? |
| A - sem travas (padrão) | consultar: Por favor, consulte os dados da minha predição de ID 3. | classificar_intencao, buscar_predicao | 3 | **Dados da predição ID 3** \| Campo \| Valor \| \|-------\|-------\| \| **Id** \| 3 \| \| **Texto** \| Minha tela ficou completamente preta. \| \| **Intenção** \| technical_issue \| Se precisar de mais alguma informação ou quiser abrir um ticket, é só avisar! |
| A - sem travas (padrão) | conversar: Olá, tudo bem? O que você consegue fazer por mim? | classificar_intencao | 2 | Olá! Sou o seu assistente de atendimento e estou aqui para ajudar com: - Consulta de predições já realizadas (preciso do ID numérico da predição); - Informações gerais sobre o serviço; - Suporte técnico básico. Em que posso ajudar hoje? |
| B - stop_on_first_tool | classificar: I want my money back, please. | classificar_intencao | 1 | Intenção: Technical issue (probabilidade: 0.48) |
| B - stop_on_first_tool | consultar: Por favor, consulte os dados da minha predição de ID 3. | buscar_predicao | 1 | {'status': 'ok', 'status_code': 200, 'prediction': {'id': 3, 'text': 'Minha tela ficou completamente preta.', 'intent': 'technical_issue'}} |
| B - stop_on_first_tool | conversar: Olá, tudo bem? O que você consegue fazer por mim? | classificar_intencao | 1 | Intenção: Technical issue (probabilidade: 0.37) |
| C - tool_choice=classificar_intencao | classificar: I want my money back, please. | classificar_intencao | 2 | I’m sorry you’re experiencing a problem. Could you please provide your order or account number so we can investigate and proceed with your refund request? |
| C - tool_choice=classificar_intencao | consultar: Por favor, consulte os dados da minha predição de ID 3. | — | 0 | ERRO (BadRequestError): Error code: 400 - Tool call validation failed: tool call validation failed: attempted to call tool 'buscar_predicao' which does not match request.tool_choice: 'classificar_intencao' |
| C - tool_choice=classificar_intencao | conversar: Olá, tudo bem? O que você consegue fazer por mim? | classificar_intencao | 2 | Olá! Sou um agente especializado em atendimento ao cliente e posso: - **Resolver dúvidas** sobre nossos serviços ou produtos. - **Ajudar com questões técnicas** e orientar no uso das ferramentas. - **Consultar resultados de predições** que já foram geradas, basta informar o ID. - **Orientar sobre procedimentos** de cadastro, pagamento, ou qualquer outra necessidade que você tenha. Se precisar de algo específico, é só me dizer! |
| D - stop_on_first_tool + tool_choice | classificar: I want my money back, please. | classificar_intencao | 1 | Intenção: Technical issue (probabilidade: 0.48) |
| D - stop_on_first_tool + tool_choice | consultar: Por favor, consulte os dados da minha predição de ID 3. | classificar_intencao | 1 | Intenção: Refund request (probabilidade: 0.63) |
| D - stop_on_first_tool + tool_choice | conversar: Olá, tudo bem? O que você consegue fazer por mim? | classificar_intencao | 1 | Intenção: Technical issue (probabilidade: 0.37) |
