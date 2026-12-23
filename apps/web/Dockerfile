# Citra Next.js — RePasok Web (sebelumnya TukarGiliran; Draf Setup Awal)
# Belum pernah di-build; dependensi & lockfile belum diinstal/dikunci.
# Target laporan: Node.js 22, Next.js 16, TypeScript (Draf Teknis 0.1 hlm. 3).

FROM node:22-alpine

WORKDIR /app

COPY package.json ./
# TODO: Salin package-lock.json dan gunakan `npm ci` setelah dependensi dikunci.
RUN npm install

COPY . .

EXPOSE 3000

CMD ["npm", "run", "dev"]
