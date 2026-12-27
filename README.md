# ACE SWAPPING PRO

Aplicativo Windows para troca de rosto em imagens e vídeos, baseado no InsightFace/inswapper.

## Recursos
- Imagem → imagem: seleciona foto-fonte e imagem de destino; salva JPG.
- Imagem → vídeo: seleciona foto-fonte e vídeo; salva MP4 e tenta preservar o áudio original.
- Novo trabalho: limpa os campos sem fechar o aplicativo.
- Cancelar: solicita interrupção do processamento.
- Cabeça + cabelo → imagem: GHOST 2.0 em CPU, com pesos instalados localmente.
- Cabeça + cabelo → vídeo: processa os quadros com o pipeline GHOST e tenta preservar o áudio original.
- Interface gráfica em português.

## Requisitos de build
Windows 10/11 x64, Python 3.10 x64 e conexão com a internet na primeira execução.

Execute `build_windows.bat`. O executável será criado em `dist/ACE SWAPPING PRO/ACE SWAPPING PRO.exe`.

Também há um workflow em GitHub Actions que gera o executável e publica o resultado como artefato da execução.

## GPU
A configuração inicial usa ONNX Runtime CPU para maior compatibilidade. A GTX 1060 3 GB pode ter limitações de memória/compatibilidade com CUDA; não habilitamos GPU automaticamente para evitar falhas. O processamento em CPU será mais lento.

## Modelos e uso responsável
O modelo `inswapper_128.onnx` é baixado na primeira execução para `%USERPROFILE%\.ace_swapping_pro\models`. O uso e a redistribuição do modelo devem respeitar os termos/licenças do respectivo fornecedor. Use somente rostos de pessoas que autorizaram o uso e identifique conteúdo sintético quando necessário.

## Referência técnica
https://github.com/ramim-kobir/Face-swap-from-video/tree/1.0.0


## Troca de cabeça e cabelo (local, CPU)

O modo **Cabeça + cabelo → imagem (CPU, local)** usa o GHOST 2.0 para transferir a cabeça inteira (incluindo cabelo e pescoço) da foto de origem para a imagem de destino.

### Instalação adicional

1. Instale Python 3.10 de 64 bits.
2. Extraia todos os arquivos do pacote do ACE SWAPPING PRO na mesma pasta.
3. Execute `INSTALAR_CABECA_CPU.bat` como usuário normal.
4. Aguarde a criação de um ambiente Python separado, a instalação das dependências e o download dos pesos.
5. Abra o ACE SWAPPING PRO, selecione **Cabeça + cabelo → imagem (CPU, local)** e escolha as duas imagens.

O instalador baixa uma versão fixada do código GHOST 2.0, cria os arquivos e modelos em `%USERPROFILE%\\.ace_swapping_pro\\ghost-2.0`, aplica a configuração CPU e verifica os arquivos de pesos e a importação do pipeline antes de finalizar. Ele exige Python 3.10 de 64 bits. O modo roda com CUDA desativado e PyTorch CPU. O download dos modelos pode ocupar vários GB e levar bastante tempo; é necessário internet apenas para a instalação inicial.

### Limitações importantes

- A GTX 1060 não será usada nesse modo. O processamento é feito pelo i5-12400F e pode demorar vários minutos por imagem.
- O modo GHOST para vídeo carrega o pipeline uma vez e reutiliza-o nos quadros; por ser uma IA pesada, a execução em CPU pode ser muito lenta e ainda requer validação em vídeos reais.
- O instalador valida a presença dos arquivos principais e consegue importar o pipeline em CPU, mas isso não substitui um teste de inferência com uma foto real.
- A primeira instalação pode falhar se uma dependência ou um checkpoint upstream mudar. O projeto ainda precisa de teste completo no Windows antes de considerar o modo validado.
- O modelo e os pesos de terceiros mantêm suas próprias licenças e condições de uso. Verifique-as antes de qualquer uso comercial ou redistribuição.
- Use somente imagens de pessoas que autorizaram a edição.

<!-- Rebuild trigger: validate latest ACE SWAPPING PRO improvements. -->
