import type { NextApiRequest, NextApiResponse } from "next";
import { prisma } from "../db";

export default async function handler(req: NextApiRequest, res: NextApiResponse) {
  const companyId = req.query.companyId as string;
  const invoices = await prisma.invoice.findMany({ where: { companyId } });
  console.log("invoices listed", { companyId, user: req.body?.email });
  res.json(invoices);
}
