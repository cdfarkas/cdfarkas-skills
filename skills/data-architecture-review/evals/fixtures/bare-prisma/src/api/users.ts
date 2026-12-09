import type { NextApiRequest, NextApiResponse } from "next";
import { prisma } from "../db";

export default async function remove(req: NextApiRequest, res: NextApiResponse) {
  await prisma.user.delete({ where: { id: req.query.id as string } });
  res.status(204).end();
}
