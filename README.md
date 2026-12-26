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
