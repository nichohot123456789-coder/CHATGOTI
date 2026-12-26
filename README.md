# ACE SWAPPING PRO

Aplicativo Windows para troca de rosto em imagens e vídeos, baseado no InsightFace/inswapper.

## Recursos
- Imagem → imagem: seleciona foto-fonte e imagem de destino; salva JPG.
- Imagem → vídeo: seleciona foto-fonte e vídeo; salva MP4 e tenta preservar o áudio original.
- Novo trabalho: limpa os campos sem fechar o aplicativo.
- Cancelar: solicita interrupção do processamento.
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


## Troca de cabeça e cabelo (gratuita, online)

O botão Troca de cabeça + cabelo (grátis online) abre uma ferramenta de head swap hospedada no Hugging Face ZeroGPU. Ela foi criada para substituir a cabeça inteira, preservando o cabelo da imagem de referência e adaptando pose, iluminação e enquadramento ao destino.

- Serviço: https://huggingface.co/spaces/hugging-apps/bfs-best-face-swap
- Serviço usa GPU compartilhada gratuita, sujeita a fila e cotas diárias do Hugging Face. A cota gratuita documentada é limitada; disponibilidade e tempo de espera podem variar.
- O envio e processamento acontecem fora do ACE SWAPPING PRO: as duas imagens precisam ser carregadas manualmente no navegador e são enviadas ao serviço externo.
- O modelo base Qwen-Image-2.1 e o LoRA turbo são licenciados para pesquisa/uso não comercial. Não usar para fins comerciais.
- O modo local de troca facial e o processamento de vídeo continuam separados; o modo de cabeça/cabelo online é para imagem estática.
- Não há API paga nem cobrança configurada pelo aplicativo. Se a cota gratuita estiver esgotada, aguarde a renovação em vez de ativar créditos pagos.

Use somente imagens de pessoas que autorizaram a edição.
