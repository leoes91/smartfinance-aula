print("==============================")
print("Sistema de controle financeiro")
print("==============================")

try:
    # Entrada de dados
    nome = input("Digite o nome do usuário: ")
    receita = float(input("Digite o valor da receita: "))
    despesa = float(input("Digite o valor da despesa: "))

except ValueError:
    print("Valor digitado inválido. Por favor, digite um número válido.")

else:
    # Processamento
    resultado = receita - despesa

    # Saída
    print(f"Usuário: {nome}")
    print(f"O resultado é: R$ {resultado:.2f}")

    if resultado > 0:
        print("O resultado é positivo.")

    elif resultado < 0:
        print("O resultado é negativo.")

    else:
        print("O resultado é zero.")

finally:
    print("======== Fim do Programa ========")