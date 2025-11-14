#  NECESSARIO RODAR UM "pip install neo4j" ANTESS

import sys
from neo4j import GraphDatabase, exceptions
# import getpass # Para pedir a senha de forma segura (opcional, mas recomendado) # REMOVIDO

# Classe principal para gerenciar as operações de logística com o Neo4j
# (Esta classe permanece IDÊNTICA à versão anterior - é o nosso "motor")
class LogisticsGraph:

    def __init__(self, uri, user, password):
        """
        Inicializa a conexão com o banco de dados Neo4j.
        """
        try:
            self.driver = GraphDatabase.driver(uri, auth=(user, password))
            self.driver.verify_connectivity()
            print("Conexão com o Neo4j estabelecida com sucesso.")
        except exceptions.ServiceUnavailable as e:
            print(f"Erro ao conectar ao Neo4j: {e}", file=sys.stderr)
            print("Verifique se o Neo4j está rodando no URI fornecido e se as credenciais estão corretas.", file=sys.stderr)
            sys.exit(1)
        except exceptions.AuthError as e:
            print(f"Erro de autenticação: {e}", file=sys.stderr)
            print("Verifique seu usuário e senha.", file=sys.stderr)
            sys.exit(1)


    def close(self):
        """
        Fecha a conexão com o banco de dados.
        """
        if self.driver:
            self.driver.close()
            print("Conexão com o Neo4j fechada.")

    # --- Função 1: Cadastro de Nós ---

    def add_centro_distribuicao(self, id, nome, endereco, cidade):
        """
        Cadastra ou atualiza um Centro de Distribuição.
        Usa MERGE para evitar duplicatas com base no 'id'.
        """
        query = """
        MERGE (cd:CentroDistribuicao {id: $id})
        ON CREATE SET cd.nome = $nome, cd.endereco = $endereco, cd.cidade = $cidade
        ON MATCH SET cd.nome = $nome, cd.endereco = $endereco, cd.cidade = $cidade
        RETURN cd
        """
        try:
            with self.driver.session() as session:
                result = session.execute_write(
                    self._execute_tx, query, id=id, nome=nome, endereco=endereco, cidade=cidade
                )
                # --- MELHORIA: Verificar se a operação foi bem-sucedida ---
                if result and result[0].get('cd'):
                    print(f"Centro de Distribuição adicionado/atualizado: {result[0]['cd']['nome']}")
                else:
                    print("Operação de cadastro de Centro de Distribuição falhou.", file=sys.stderr)
        except Exception as e:
            print(f"Erro ao adicionar Centro de Distribuição: {e}", file=sys.stderr)

    def add_ponto_coleta(self, id, nome, endereco, capacidade_carga):
        """
        Cadastra ou atualiza um Ponto de Coleta (Hub).
        Usa MERGE para evitar duplicatas com base no 'id'.
        """
        query = """
        MERGE (pc:PontoColeta {id: $id})
        ON CREATE SET pc.nome = $nome, pc.endereco = $endereco, pc.capacidade_carga = $capacidade_carga
        ON MATCH SET pc.nome = $nome, pc.endereco = $endereco, pc.capacidade_carga = $capacidade_carga
        RETURN pc
        """
        try:
            with self.driver.session() as session:
                result = session.execute_write(
                    self._execute_tx, query, id=id, nome=nome, endereco=endereco, capacidade_carga=capacidade_carga
                )
                # --- MELHORIA: Verificar se a operação foi bem-sucedida ---
                if result and result[0].get('pc'):
                    print(f"Ponto de Coleta adicionado/atualizado: {result[0]['pc']['nome']}")
                else:
                    print("Operação de cadastro de Ponto de Coleta falhou.", file=sys.stderr)
        except Exception as e:
            print(f"Erro ao adicionar Ponto de Coleta: {e}", file=sys.stderr)

    def add_cliente(self, id, nome, endereco_entrega):
        """
        Cadastra ou atualiza um Cliente.
        Usa MERGE para evitar duplicatas com base no 'id'.
        """
        query = """
        MERGE (c:Cliente {id: $id})
        ON CREATE SET c.nome = $nome, c.endereco_entrega = $endereco_entrega
        ON MATCH SET c.nome = $nome, c.endereco_entrega = $endereco_entrega
        RETURN c
        """
        try:
            with self.driver.session() as session:
                result = session.execute_write(
                    self._execute_tx, query, id=id, nome=nome, endereco_entrega=endereco_entrega
                )
                # --- MELHORIA: Verificar se a operação foi bem-sucedida ---
                if result and result[0].get('c'):
                    print(f"Cliente adicionado/atualizado: {result[0]['c']['nome']}")
                else:
                    print("Operação de cadastro de Cliente falhou.", file=sys.stderr)
        except Exception as e:
            print(f"Erro ao adicionar Cliente: {e}", file=sys.stderr)

    # --- Função 2: Cadastro de Relacionamentos ---

    def add_rota(self, id_origem, id_destino, distancia, tempo_medio, custo_pedagio=0.0):
        """
        Cria ou atualiza um relacionamento :ROTA_PARA entre dois nós (identificados por seus IDs).
        """
        query = """
        MATCH (a {id: $id_origem})
        MATCH (b {id: $id_destino})
        MERGE (a)-[r:ROTA_PARA]->(b)
        ON CREATE SET r.distancia = $distancia, r.tempo_medio = $tempo_medio, r.custo_pedagio = $custo_pedagio
        ON MATCH SET r.distancia = $distancia, r.tempo_medio = $tempo_medio, r.custo_pedagio = $custo_pedagio
        RETURN type(r) AS tipo_relacionamento
        """
        try:
            with self.driver.session() as session:
                result = session.execute_write(
                    self._execute_tx, query, id_origem=id_origem, id_destino=id_destino, 
                    distancia=distancia, tempo_medio=tempo_medio, custo_pedagio=custo_pedagio
                )
                # --- MELHORIA: Verificar se a rota foi criada e dar feedback de erro específico ---
                if result and result[0].get('tipo_relacionamento'):
                    print(f"Rota :ROTA_PARA criada/atualizada de {id_origem} para {id_destino}.")
                else:
                    print(f"Erro: Não foi possível criar rota. Verifique se os IDs '{id_origem}' e '{id_destino}' existem.", file=sys.stderr)
        except Exception as e:
            print(f"Erro ao adicionar Rota: {e}", file=sys.stderr)

    # --- Função 3: Consultas de Otimização ---

    def find_shortest_path(self, start_id, end_id, weight_property):
        """
        Encontra o caminho mais curto entre dois nós com base em uma propriedade de peso.
        (Cobre Otimização 1 e 2).
        
        Esta consulta nativa encontra TODOS os caminhos, calcula o peso de cada um
        usando REDUCE, ordena pelo peso e retorna o menor (LIMIT 1).
        """
        query = f"""
        MATCH (start {{id: $start_id}}), (end {{id: $end_id}})
        MATCH p = (start)-[:ROTA_PARA*]->(end)
        WITH p, REDUCE(weight = 0.0, r IN relationships(p) | weight + r.{weight_property}) AS total_weight
        RETURN [node IN nodes(p) | node.id] AS rota, total_weight
        ORDER BY total_weight ASC
        LIMIT 1
        """
        try:
            with self.driver.session() as session:
                result = session.execute_read(self._execute_tx, query, start_id=start_id, end_id=end_id)
                if not result:
                    return None
                return result[0]
        except Exception as e:
            print(f"Erro ao buscar rota mais curta: {e}", file=sys.stderr)
            return None

    def find_shortest_path_avoiding(self, start_id, end_id, avoid_id, weight_property):
        """
        Encontra o caminho mais curto, mas evitando um nó específico.
        (Cobre Otimização 3 - Análise de Falha).
        
        A cláusula WHERE NONE garante que o nó a ser evitado não esteja em
        nenhum dos caminhos considerados.
        """
        query = f"""
        MATCH (start {{id: $start_id}}), (end {{id: $end_id}}), (avoid {{id: $avoid_id}})
        MATCH p = (start)-[:ROTA_PARA*]->(end)
        WHERE NONE(node IN nodes(p) WHERE node = avoid)
        WITH p, REDUCE(weight = 0.0, r IN relationships(p) | weight + r.{weight_property}) AS total_weight
        RETURN [node IN nodes(p) | node.id] AS rota, total_weight
        ORDER BY total_weight ASC
        LIMIT 1
        """
        try:
            with self.driver.session() as session:
                result = session.execute_read(self._execute_tx, query, start_id=start_id, end_id=end_id, avoid_id=avoid_id)
                if not result:
                    return None
                return result[0]
        except Exception as e:
            print(f"Erro ao buscar rota (evitando nó): {e}", file=sys.stderr)
            return None

    # --- Funções Auxiliares e de Limpeza ---

    def clear_database(self):
        """
        Limpa todos os nós e relacionamentos do banco de dados.
        Útil para testes.
        """
        print("Limpando o banco de dados...")
        query = "MATCH (n) DETACH DELETE n"
        try:
            with self.driver.session() as session:
                session.execute_write(self._execute_tx, query)
            print("Banco de dados limpo.")
        except Exception as e:
            print(f"Erro ao limpar o banco de dados: {e}", file=sys.stderr)

    @staticmethod
    def _execute_tx(tx, query, **parameters):
        """
        Função auxiliar para executar uma transação (leitura ou escrita).
        """
        result = tx.run(query, **parameters)
        # Consome o resultado para obter os registros
        return [record for record in result]


# --- Funções do Front-end (Menu Interativo) ---

def get_numeric_input(prompt, input_type=float, default=None):
    """
    Função auxiliar para garantir que o usuário insira um número.
    --- MELHORIA: Aceita um valor padrão (default) se o usuário apenas teclar Enter. ---
    """
    while True:
        try:
            value_str = input(prompt)
            # Se o usuário não digitar nada e um padrão for fornecido
            if not value_str and default is not None:
                return default
            value = input_type(value_str)
            return value
        except ValueError:
            print(f"Entrada inválida. Por favor, insira um número válido ({input_type.__name__}).")

def menu_cadastro(logistica_app):
    """
    Exibe o menu de cadastro de Nós e Relacionamentos (Funções 1 e 2).
    """
    while True:
        print("\n--- Menu de Cadastro ---")
        print("1. Cadastrar Centro de Distribuição")
        print("2. Cadastrar Ponto de Coleta (Hub)")
        print("3. Cadastrar Cliente")
        print("4. Cadastrar Rota (Relacionamento)")
        print("0. Voltar ao Menu Principal")
        
        choice = input("Escolha uma opção: ")

        if choice == '1':
            print("\n[Novo Centro de Distribuição]")
            id = input("ID (ex: CD_SP): ")
            nome = input("Nome (ex: Centro de Distribuição SP): ")
            endereco = input("Endereço: ")
            cidade = input("Cidade: ")
            logistica_app.add_centro_distribuicao(id, nome, endereco, cidade)
        
        elif choice == '2':
            print("\n[Novo Ponto de Coleta]")
            id = input("ID (ex: HUB_CAMPINAS): ")
            nome = input("Nome (ex: Hub de Campinas): ")
            endereco = input("Endereço: ")
            capacidade = get_numeric_input("Capacidade de Carga (ex: 5000): ", int)
            logistica_app.add_ponto_coleta(id, nome, endereco, capacidade)
            
        elif choice == '3':
            print("\n[Novo Cliente]")
            id = input("ID (ex: CLIENTE_A): ")
            nome = input("Nome (ex: Cliente A): ")
            endereco_entrega = input("Endereço de Entrega: ")
            logistica_app.add_cliente(id, nome, endereco_entrega)
            
        elif choice == '4':
            print("\n[Nova Rota]")
            id_origem = input("ID do Ponto de Origem (ex: CD_SP): ")
            id_destino = input("ID do Ponto de Destino (ex: HUB_CAMPINAS): ")
            distancia = get_numeric_input("Distância (km): ", float)
            tempo_medio = get_numeric_input("Tempo Médio (min): ", float)
            # --- MELHORIA: Usar o 'default=0.0' para tornar o campo opcional ---
            custo_pedagio = get_numeric_input("Custo Pedágio (opcional, [Enter] para 0): ", float, default=0.0)
            logistica_app.add_rota(id_origem, id_destino, distancia, tempo_medio, custo_pedagio)
        
        elif choice == '0':
            break
        else:
            print("Opção inválida. Tente novamente.")

def menu_consultas(logistica_app):
    """
    Exibe o menu de Consultas de Otimização (Função 3).
    """
    while True:
        print("\n--- Menu de Consultas de Otimização ---")
        print("1. Encontrar Rota mais Curta (por Distância)")
        print("2. Encontrar Rota mais Rápida (por Tempo)")
        print("3. Análise de Falha (Rota alternativa evitando um Hub)")
        print("0. Voltar ao Menu Principal")
        
        choice = input("Escolha uma opção: ")

        if choice == '1' or choice == '2':
            propriedade = "distancia" if choice == '1' else "tempo_medio"
            unidade = "km" if choice == '1' else "min"
            tipo_rota = "CURTA (km)" if choice == '1' else "RÁPIDA (min)"
            
            print(f"\n[Consulta: Rota mais {tipo_rota}]")
            start_id = input("ID do Ponto de Partida (ex: CD_SP): ")
            end_id = input("ID do Ponto de Destino (ex: CLIENTE_A): ")
            
            rota = logistica_app.find_shortest_path(start_id, end_id, propriedade)
            
            if rota:
                print(f"  -> Rota Encontrada: {' -> '.join(rota['rota'])}")
                print(f"  -> Custo Total: {rota['total_weight']:.2f} {unidade}")
            else:
                print(f"  -> Nenhuma rota encontrada entre {start_id} e {end_id}.")
        
        elif choice == '3':
            print("\n[Consulta: Análise de Falha (Rota Alternativa)]")
            start_id = input("ID do Ponto de Partida (ex: CD_SP): ")
            end_id = input("ID do Ponto de Destino (ex: CLIENTE_B): ")
            avoid_id = input("ID do Ponto de Coleta a ser EVITADO (ex: HUB_SJC): ")
            
            print("Qual critério usar para a rota alternativa?")
            print("1. Distância (mais curta)")
            print("2. Tempo (mais rápida)")
            crit_choice = input("Escolha (1 ou 2): ")
            
            if crit_choice == '1':
                propriedade = "distancia"
                unidade = "km"
            elif crit_choice == '2':
                propriedade = "tempo_medio"
                unidade = "min"
            else:
                print("Opção inválida.")
                continue

            rota = logistica_app.find_shortest_path_avoiding(start_id, end_id, avoid_id, propriedade)
            
            if rota:
                print(f"  -> Rota Alternativa Encontrada (evitando {avoid_id}): {' -> '.join(rota['rota'])}")
                print(f"  -> Custo Total: {rota['total_weight']:.2f} {unidade}")
            else:
                print(f"  -> Nenhuma rota alternativa encontrada entre {start_id} e {end_id} evitando {avoid_id}.")
        
        elif choice == '0':
            break
        else:
            print("Opção inválida. Tente novamente.")


# --- Bloco de Execução Principal (Aplicação de Console) ---
if __name__ == "__main__":
    

    #credenciais do Neo4j Aura
    URI = "neo4j+s://640c3790.databases.neo4j.io"
    USER = "neo4j" # O usuário padrão do Aura é 'neo4j'
    
    PASSWORD = "NYMR1xxALNIYV_v4qie3wDo811v3t4MwlG1WjYRi9xk" # <- COLOQUE SUA SENHA AQUI

    logistica_app = None
    try:
        # 1. Conectar ao banco de dados
        print(f"Conectando ao banco de dados em {URI}...")
        logistica_app = LogisticsGraph(URI, USER, PASSWORD)

        # 2. Loop do Menu Principal
        while True:
            print("\n--- MENU PRINCIPAL: OTIMIZAÇÃO DE ROTAS (NEO4J) ---")
            print("1. Gerenciar Cadastros (Nós e Rotas)")
            print("2. Consultas de Otimização de Rotas")
            # print("3. LIMPAR TODO o Banco de Dados (CUIDADO!)") # REMOVIDO
            print("0. Sair")
            
            main_choice = input("Escolha uma opção: ")

            if main_choice == '1':
                menu_cadastro(logistica_app)
            
            elif main_choice == '2':
                menu_consultas(logistica_app)
            
  
            elif main_choice == '0':
                print("Saindo...")
                break
            
            else:
                print("Opção inválida. Tente novamente.")

    except exceptions.AuthError:
        # Erro de autenticação já é tratado na classe, mas podemos pegar aqui de novo
        print("\n[ERRO FATAL] A senha informada está incorreta. Encerrando aplicação.", file=sys.stderr)
    except exceptions.ServiceUnavailable as e:
        print(f"\n[ERRO FATAL] Não foi possível conectar ao banco de dados: {e}", file=sys.stderr)
    except Exception as e:
        print(f"\nOcorreu um erro inesperado: {e}", file=sys.stderr)
    
    finally:
        # 4. Fechar a conexão
        if logistica_app:
            logistica_app.close()



            