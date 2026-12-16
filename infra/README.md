# AWS setup (about 10 minutes)

[`aws.yaml`](aws.yaml) creates a private S3 bucket and a role that only this repository's
`main` branch can use, and only to upload. You need an AWS account.

1. Open <https://api.github.com/repos/m3metic/uae-market-pipeline> and note two numbers: the first
   `id` (the repository) and the `id` inside `owner`.
2. In the AWS console, pick a region (top right), open **CloudFormation**, then **Create stack**,
   **With new resources**, **Upload a template file**, and choose `infra/aws.yaml`.
3. Name the stack `uae-market`, enter the two numbers, and leave the rest. Tick the box that
   acknowledges IAM resources, and create it.
4. When it says `CREATE_COMPLETE`, open the **Outputs** tab.
5. On GitHub, open the repository's **Settings > Secrets and variables > Actions > Variables** and add:

   | Variable | Output to copy |
   |---|---|
   | `AWS_ROLE_ARN` | `AwsRoleArn` |
   | `AWS_REGION` | `AwsRegion` |
   | `S3_BUCKET` | `S3Bucket` |

6. Open **Actions > Daily data update > Run workflow**. When it finishes, the bucket holds
   `uae-market/latest/` and `uae-market/snapshots/date=.../`.

Until the variables are set, the pipeline skips the AWS steps and works as before.

**Cost.** The outputs are about 0.6 MB a day, so roughly 150 MB a year. Set a small budget alert in
AWS Billing anyway.

**If "Sign in to AWS" fails** with `Not authorized to perform sts:AssumeRoleWithWebIdentity`, one of
the two numbers is probably wrong: update the stack with the right ones. If stack creation fails because
the identity provider already exists, create it again with `CreateGitHubProvider` set to `no`.

**To remove it**, delete the stack. The bucket is kept on purpose; empty and delete it in S3.
